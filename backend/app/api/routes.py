from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Form, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field

from app.api.image_url import ImageUrlError, fetch_image, resolve_host
from app.extraction.url_parser import InvalidSourceUrl, parse_source_url, resolve_source_url
from app.schemas import ComparisonJob, Currency, InputType, Platform
from app.services.container import Services
from app.services.deals import Deal
from app.services.featured import FeaturedProduct, listing_from_meta, pick_featured


def language_of(request: Request) -> str:
    """The shopper's language for advice and review insights (the app sends Accept-Language): en, ms or zh."""
    wanted = request.headers.get("accept-language", "").lower()
    return next((code for code in ("ms", "zh") if wanted.startswith(code)), "en")


router = APIRouter(prefix="/api")

# Leading bytes of the accepted image formats; the client-supplied content type is not trusted.
_IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


class LinkCompareRequest(BaseModel):
    url: str
    refresh: bool = False


class JobCreated(BaseModel):
    job_id: str


def _services(request: Request) -> Services:
    return request.app.state.services


def sniff_image_type(head: bytes) -> str | None:
    for signature, mime in _IMAGE_SIGNATURES.items():
        if head.startswith(signature):
            return mime
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


class ProductCompareRequest(BaseModel):
    platform: Platform
    product_id: str
    refresh: bool = False


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    services = _services(request)
    return {
        "status": "ok",
        "demo_mode": services.settings.demo_mode,
        "image_search": services.comparison.image_search_available,
        "photo_identifier": "google" if services.settings.google_vision_api_key else "local",
        "platforms": services.comparison.platform_health(),
    }


@router.post("/platforms/{platform}/resume")
async def resume_platform(platform: Platform, request: Request) -> dict[str, Any]:
    """'I've done it, check now': after solving a verification check in Pricee's Chrome, probe the
    marketplace straight away and lift its cool-down if it answers normally."""
    services = _services(request)
    resumed = await services.checks.resume(platform) if services.checks else True
    return {"platform": platform.value, "resumed": resumed,
            "status": services.comparison.platform_health()[platform.value]}


@router.get("/featured")
async def featured(request: Request, category: str | None = None, limit: int = Query(12, ge=1, le=24)
                   ) -> list[FeaturedProduct]:
    services = _services(request)
    # Well-known products with a recent comparison first; listings Pricee has seen fill any remaining places.
    popular = [FeaturedProduct(platform=e.platform, product_id=e.product_id, title=e.title, image_url=e.image_url,
                               product_url=e.product_url, category=e.category, price=e.best_total_myr,
                               currency=Currency.MYR, query=e.query)
               for e in services.popular.entries(category) if e.image_url][:limit]
    index = services.visual_index
    seen = {(p.platform, p.product_id) for p in popular}
    rest = [p for p in (pick_featured(index.items(), category, limit) if index is not None else [])
            if (p.platform, p.product_id) not in seen]
    return popular + rest[: limit - len(popular)]


@router.get("/deals")
async def deals(request: Request, limit: int = Query(12, ge=1, le=50)) -> list[Deal]:
    return _services(request).deals.recent(limit)


@router.post("/compare/product", status_code=status.HTTP_202_ACCEPTED)
async def compare_product(body: ProductCompareRequest, request: Request) -> JobCreated:
    """Compare a product from 'Popular to compare'. Shopee/Lazada items are re-read live from their page."""
    services = _services(request)
    meta = services.visual_index.get(body.platform.value, body.product_id) if services.visual_index else None
    if meta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That product isn't available any more.")
    job = services.jobs.create(InputType.LINK, language_of(request))
    if services.comparison.reads_links(body.platform):
        parsed = parse_source_url(meta["product_url"], services.settings.allowed_source_domains)
        work = services.comparison.compare_link(job, parsed, body.refresh)
    else:
        work = services.comparison.compare_listing(job, listing_from_meta(meta), body.refresh)
    services.jobs.start(job, work)
    return JobCreated(job_id=job.id)


@router.post("/compare/link", status_code=status.HTTP_202_ACCEPTED)
async def compare_link(body: LinkCompareRequest, request: Request) -> JobCreated:
    services = _services(request)
    try:
        parsed = await resolve_source_url(body.url, services.settings.allowed_source_domains)
    except InvalidSourceUrl as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    job = services.jobs.create(InputType.LINK, language_of(request))
    services.jobs.start(job, services.comparison.compare_link(job, parsed, body.refresh))
    return JobCreated(job_id=job.id)


@router.post("/compare/image", status_code=status.HTTP_202_ACCEPTED)
async def compare_image(file: UploadFile, request: Request, refresh: bool = False,
                        name: Annotated[str | None, Form(max_length=200)] = None) -> JobCreated:
    """Photo search. `name` (from 'Not right? Try: …') skips identification and searches for that name."""
    services = _services(request)
    limit = services.settings.max_image_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            f"Images must be {limit // (1024 * 1024)} MB or smaller.")
    if sniff_image_type(data[:16]) is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a JPEG, PNG or WebP image.")
    if not services.comparison.image_search_available:
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED,
                            "Image search needs the AI models, which aren't installed on this server.")
    job = services.jobs.create(InputType.IMAGE, language_of(request))
    services.jobs.start(job, services.comparison.compare_image(job, data, refresh, name=name or None))
    return JobCreated(job_id=job.id)


class TextCompareRequest(BaseModel):
    query: Annotated[str, Field(min_length=2, max_length=150)]
    refresh: bool = False


@router.post("/compare/text", status_code=status.HTTP_202_ACCEPTED)
async def compare_text(body: TextCompareRequest, request: Request) -> JobCreated:
    """Search by product name ('Anker power bank 10000mAh')."""
    services = _services(request)
    job = services.jobs.create(InputType.TEXT, language_of(request))
    services.jobs.start(job, services.comparison.compare_text(job, body.query, body.refresh))
    return JobCreated(job_id=job.id)


class ImageUrlCompareRequest(BaseModel):
    url: str
    name: str | None = None


@router.post("/compare/image-url", status_code=status.HTTP_202_ACCEPTED)
async def compare_image_url(body: ImageUrlCompareRequest, request: Request) -> JobCreated:
    """Photo search from an image link dropped on the page (downloaded with SSRF safeguards)."""
    services = _services(request)
    if not services.comparison.image_search_available:
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED,
                            "Image search needs the AI models, which aren't installed on this server.")
    try:
        async with httpx.AsyncClient() as client:
            data = await fetch_image(body.url, max_bytes=services.settings.max_image_bytes, timeout=8.0,
                                     client=client, sniff=sniff_image_type,
                                     resolve=getattr(request.app.state, "resolve_host", resolve_host))
    except ImageUrlError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    job = services.jobs.create(InputType.IMAGE, language_of(request))
    services.jobs.start(job, services.comparison.compare_image(job, data, name=body.name or None))
    return JobCreated(job_id=job.id)


@router.get("/compare/{job_id}")
async def get_comparison(job_id: str, request: Request) -> ComparisonJob:
    job = _services(request).jobs.get(job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comparison not found or expired.")
    return job

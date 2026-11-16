from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from pydantic import BaseModel

from app.extraction.url_parser import InvalidSourceUrl, resolve_source_url
from app.schemas import ComparisonJob, InputType
from app.services.container import Services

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


@router.get("/health")
async def health(request: Request) -> dict[str, str | bool]:
    return {"status": "ok", "demo_mode": _services(request).settings.demo_mode}


@router.post("/compare/link", status_code=status.HTTP_202_ACCEPTED)
async def compare_link(body: LinkCompareRequest, request: Request) -> JobCreated:
    services = _services(request)
    try:
        parsed = await resolve_source_url(body.url, services.settings.allowed_source_domains)
    except InvalidSourceUrl as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    job = services.jobs.create(InputType.LINK)
    services.jobs.start(job, services.comparison.compare_link(job, parsed, body.refresh))
    return JobCreated(job_id=job.id)


@router.post("/compare/image", status_code=status.HTTP_202_ACCEPTED)
async def compare_image(file: UploadFile, request: Request, refresh: bool = False) -> JobCreated:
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
    job = services.jobs.create(InputType.IMAGE)
    services.jobs.start(job, services.comparison.compare_image(job, data, refresh))
    return JobCreated(job_id=job.id)


@router.get("/compare/{job_id}")
async def get_comparison(job_id: str, request: Request) -> ComparisonJob:
    job = _services(request).jobs.get(job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comparison not found or expired.")
    return job

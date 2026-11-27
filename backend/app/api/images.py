"""Image relay for marketplace product photos: GET /img?u=<image url>.

AliExpress's image servers throttle (HTTP 429) a connection that asks for many full-size photos in a short
time, and a results page asks for a dozen at once. The relay fetches each photo once, as a small thumbnail
where the CDN offers one, keeps it for a week, and serves it to the app from Pricee itself.

It only relays images from known marketplace image hosts (so it can't be used as an open proxy), downloads
through the SSRF-guarded fetch_image (public addresses only, image types checked from the bytes, size and
time limits), and needs no access key (images are loaded by <img> tags, which can't send one).
"""

import logging
import re
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from app.api.image_url import ImageUrlError, fetch_image, resolve_host

log = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_HOSTS = ("aliexpress-media.com", "alicdn.com", "aliexpress.com", "susercontent.com", "slatic.net",
                 "lazcdn.com", "lazada.com.my", "taobaocdn.com", "tbcdn.cn", "ibyteimg.com", "tiktokcdn.com")
THUMB_HOSTS = ("aliexpress-media.com", "alicdn.com")
_SIZED = re.compile(r"_\d+x\d+", re.IGNORECASE)
_PLAIN_IMAGE = re.compile(r"\.(jpe?g|png|webp)$", re.IGNORECASE)
MAX_BYTES = 2 * 1024 * 1024
TTL = 7 * 24 * 3600
_SIGNATURES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


def sniff(head: bytes) -> str | None:
    for signature, mime in _SIGNATURES.items():
        if head.startswith(signature):
            return mime
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def allowed(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def thumbnail(url: str, size: int = 350) -> str:
    """'…/kf/S123.jpg' → '…/kf/S123.jpg_350x350.jpg' on Alibaba CDNs (a fraction of the bytes)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if (any(host.endswith(h) for h in THUMB_HOSTS) and _PLAIN_IMAGE.search(parts.path)
            and not _SIZED.search(parts.path) and not parts.query):
        return f"{url}_{size}x{size}.jpg"
    return url


@router.get("/img", include_in_schema=False)
async def relay_image(request: Request, u: str = Query(..., max_length=1000)) -> Response:
    if not allowed(u):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only marketplace product images are relayed.")
    cache = getattr(request.app.state.services, "cache", None)
    key = f"img:v1:{u}"
    if cache is not None and (hit := cache.get(key)) is not None:
        body, mime = hit
        return _image(body, mime)
    resolve = getattr(request.app.state, "resolve_host", resolve_host)
    body = None
    async with httpx.AsyncClient() as client:
        for candidate in dict.fromkeys((thumbnail(u), u)):  # the thumbnail first, the original if that fails
            try:
                body = await fetch_image(candidate, max_bytes=MAX_BYTES, timeout=8.0, client=client, sniff=sniff,
                                         resolve=resolve)
                break
            except ImageUrlError as exc:
                log.debug("Image relay: %s for %s", exc, candidate)
    if body is None:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The marketplace didn't send this image.")
    mime = sniff(body[:16]) or "image/jpeg"
    if cache is not None:
        cache.set(key, (body, mime), expire=TTL)
    return _image(body, mime)


def _image(body: bytes, mime: str) -> Response:
    return Response(body, media_type=mime, headers={"Cache-Control": "public, max-age=86400"})

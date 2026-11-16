"""Download listing images and turn them into CLIP vectors, remembering vectors per image URL."""

import asyncio
import io
from collections import OrderedDict
from urllib.parse import urlparse

import httpx
import numpy as np
from PIL import Image

from app.matching.embeddings import Encoders

MAX_BYTES = 4 * 1024 * 1024
THUMBNAIL = (336, 336)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/141 Safari/537.36"}


def thumbnail_url(url: str) -> str:
    """Ask the marketplace CDN for a small rendition: CLIP only looks at 224 px anyway."""
    host = urlparse(url).hostname or ""
    if host.endswith("susercontent.com") and not url.endswith("_tn"):  # Shopee
        return url + "_tn"
    if host.endswith(("slatic.net", "alicdn.com", "aliexpress-media.com")) and url.endswith((".jpg", ".png")):
        return url + "_220x220.jpg"  # Lazada, Taobao, AliExpress
    return url


def decode(data: bytes) -> Image.Image | None:
    try:
        image = Image.open(io.BytesIO(data))
        image.thumbnail(THUMBNAIL)
        return image.convert("RGB")
    except Exception:  # corrupt or unsupported image
        return None


class ImageVectors:
    def __init__(self, encoders: Encoders, max_cache: int = 5000, concurrency: int = 8) -> None:
        self._encoders = encoders
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._max_cache = max_cache
        self._fetch_slots = asyncio.Semaphore(concurrency)

    async def _download(self, client: httpx.AsyncClient, url: str) -> Image.Image | None:
        async with self._fetch_slots:
            try:
                response = await client.get(thumbnail_url(url))
                if response.status_code != 200:  # thumbnail rendition missing: fall back to the original
                    response = await client.get(url)
                response.raise_for_status()
            except httpx.HTTPError:
                return None
        return decode(response.content[:MAX_BYTES]) if len(response.content) <= MAX_BYTES else None

    async def for_urls(self, urls: list[str | None]) -> list[np.ndarray | None]:
        """One vector per URL (None when missing or unreadable). Cached by URL."""
        wanted = [u for u in dict.fromkeys(urls) if u and u not in self._cache]
        if wanted:
            async with httpx.AsyncClient(timeout=6, headers=HEADERS, follow_redirects=True) as client:
                images = await asyncio.gather(*(self._download(client, u) for u in wanted))
            ok = [(u, img) for u, img in zip(wanted, images, strict=True) if img is not None]
            if ok:
                vectors = await asyncio.to_thread(self._encoders.images, [img for _, img in ok])
                for (url, _), vector in zip(ok, vectors, strict=True):
                    self._remember(url, vector)
        return [self._cache.get(u) if u else None for u in urls]

    async def for_bytes(self, data: bytes) -> np.ndarray | None:
        image = decode(data)
        if image is None:
            return None
        return (await asyncio.to_thread(self._encoders.images, [image]))[0]

    def _remember(self, url: str, vector: np.ndarray) -> None:
        self._cache[url] = vector
        self._cache.move_to_end(url)
        while len(self._cache) > self._max_cache:
            self._cache.popitem(last=False)

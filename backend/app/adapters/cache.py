"""Listing cache: fresh for an hour, kept for a day as a fallback, and shared between identical searches.

- Fresh hit (younger than the TTL): served without touching the marketplace.
- Older entry: a live search is tried; if the marketplace is cooling down after a check, busy, slow or
  failing, the saved results are used instead (StaleResults carries them and their age, so the shopper is
  told how old they are). Nothing is ever presented as live when it isn't.
- Identical searches running at the same time share one live request (single flight), and search keys
  ignore word order and repeats, so 'anker power bank' and 'power bank anker' share an entry.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import diskcache

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery, StaleResults
from app.extraction.normalizer import clean_title
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import ProductListing, ReviewSet

log = logging.getLogger(__name__)


def search_key(platform: str, text: str) -> str:
    words = sorted(set(clean_title(text).split()))
    return f"{platform}:search:v2:{' '.join(words)}"


@dataclass
class _Entry:
    items: list[ProductListing]
    saved_at: datetime

    def age_seconds(self, now: datetime) -> float:
        return (now - self.saved_at).total_seconds()


class CachedAdapter(PlatformAdapter):
    """Wraps an adapter; `refresh=True` skips fresh entries but still falls back to saved ones on failure."""

    def __init__(self, inner: PlatformAdapter, cache: diskcache.Cache, ttl_seconds: int,
                 stale_seconds: int = 86400, live_deadline_seconds: float | None = None,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self.platform = inner.platform  # type: ignore[misc]
        self._inner = inner
        self._cache = cache
        self._ttl = ttl_seconds
        self._stale = max(stale_seconds, ttl_seconds)
        self._deadline = live_deadline_seconds
        self._clock = clock
        self._inflight: dict[str, asyncio.Task[Any]] = {}

    @property
    def inner(self) -> PlatformAdapter:
        return self._inner

    # -- storage -----------------------------------------------------------------------------------

    def _load(self, key: str) -> _Entry | None:
        raw = self._cache.get(key)
        if raw is None:
            return None
        if isinstance(raw, list):  # entries written before saved_at was recorded
            items = [ProductListing.model_validate(i) for i in raw]
            return _Entry(items, min((i.retrieved_at for i in items), default=self._clock()))
        if isinstance(raw, dict) and "items" in raw:
            return _Entry([ProductListing.model_validate(i) for i in raw["items"]],
                          datetime.fromisoformat(raw["saved_at"]))
        if isinstance(raw, dict):  # a single product saved before this format
            listing = ProductListing.model_validate(raw)
            return _Entry([listing], listing.retrieved_at)
        return None

    def _save(self, key: str, items: list[ProductListing]) -> None:
        payload = {"saved_at": self._clock().isoformat(), "items": [i.model_dump(mode="json") for i in items]}
        self._cache.set(key, payload, expire=self._stale)

    # -- live calls --------------------------------------------------------------------------------

    async def _shared(self, key: str, make: Callable[[], Awaitable[Any]]) -> Any:
        task = self._inflight.get(key)
        if task is None:
            task = asyncio.ensure_future(make())
            self._inflight[key] = task

            def done(t: asyncio.Task[Any]) -> None:
                self._inflight.pop(key, None)
                if not t.cancelled():
                    t.exception()  # mark it retrieved: a caller cut short by the deadline may not await it

            task.add_done_callback(done)
        return await asyncio.shield(task)

    async def _live(self, key: str, make: Callable[[], Awaitable[Any]], saved: _Entry | None) -> Any:
        """Live call; with saved results to fall back on, a slow marketplace is cut short."""
        if saved is not None and self._deadline:
            async with asyncio.timeout(self._deadline):
                return await self._shared(key, make)
        return await self._shared(key, make)

    def _fallback(self, exc: BaseException, saved: _Entry | None) -> StaleResults | None:
        if saved is None:
            return None
        if isinstance(exc, TimeoutError):
            reason = "it was slow to answer"
        elif isinstance(exc, AdapterError):
            reason = str(exc)
        else:
            reason = "it couldn't be reached"
        return StaleResults(saved.items, reason, saved.saved_at)

    # -- adapter API -------------------------------------------------------------------------------

    def reads_reviews(self) -> bool:
        return self._inner.reads_reviews()

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        """Reviews change slowly: kept for a day (the stale window), and never presented as fresher than they are."""
        key = f"{self.platform}:reviews:v1:{listing.product_id}"
        raw = self._cache.get(key)
        if raw is not None:
            return ReviewSet.model_validate(raw)
        reviews = await self._shared(key, lambda: self._inner.get_reviews(listing))
        self._cache.set(key, reviews.model_dump(mode="json"), expire=self._stale)
        return reviews

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        key = search_key(self.platform, query.text)
        saved = self._load(key)
        if saved and not query.refresh and saved.age_seconds(self._clock()) < self._ttl:
            return saved.items[: query.limit]
        try:
            listings = await self._live(key, lambda: self._inner.search(query), saved)
        except Exception as exc:
            if (stale := self._fallback(exc, saved)) is not None:
                stale.listings = stale.listings[: query.limit]
                raise stale from exc
            raise
        if listings:  # an empty result may be a transient block, so it isn't saved
            self._save(key, listings)
        return listings[: query.limit]

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        key = f"{self.platform}:product:{source.product_id}:{source.sku_id or ''}"
        saved = self._load(key)
        if saved and not refresh and saved.age_seconds(self._clock()) < self._ttl:
            return saved.items[0]
        try:
            listing = await self._live(key, lambda: self._inner.get_product(source, refresh), saved)
        except Exception as exc:
            if (stale := self._fallback(exc, saved)) is not None:
                raise stale from exc
            raise
        self._save(key, [listing])
        return listing

    async def is_available(self) -> bool:
        return await self._inner.is_available()


def open_cache(data_dir: Path) -> diskcache.Cache:
    return diskcache.Cache(str(data_dir / "listing-cache"))

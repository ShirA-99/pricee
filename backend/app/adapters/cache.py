"""Listing cache: reuse a platform's results for up to an hour so repeat searches don't re-scrape."""

from pathlib import Path

import diskcache

from app.adapters.base import PlatformAdapter, SearchQuery
from app.extraction.normalizer import clean_title
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import ProductListing


class CachedAdapter(PlatformAdapter):
    """Wraps an adapter; `refresh=True` bypasses the cache and stores the fresh result."""

    def __init__(self, inner: PlatformAdapter, cache: diskcache.Cache, ttl_seconds: int) -> None:
        self.platform = inner.platform  # type: ignore[misc]
        self._inner = inner
        self._cache = cache
        self._ttl = ttl_seconds

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        key = f"{self.platform}:search:{clean_title(query.text)}:{query.limit}"
        if not query.refresh and (hit := self._cache.get(key)) is not None:
            return [ProductListing.model_validate(item) for item in hit]
        listings = await self._inner.search(query)
        if listings:  # an empty result may be a transient block, so it isn't cached
            self._cache.set(key, [item.model_dump(mode="json") for item in listings], expire=self._ttl)
        return listings

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        key = f"{self.platform}:product:{source.product_id}:{source.sku_id or ''}"
        if not refresh and (hit := self._cache.get(key)) is not None:
            return ProductListing.model_validate(hit)
        listing = await self._inner.get_product(source, refresh)
        self._cache.set(key, listing.model_dump(mode="json"), expire=self._ttl)
        return listing

    async def is_available(self) -> bool:
        return await self._inner.is_available()


def open_cache(data_dir: Path) -> diskcache.Cache:
    return diskcache.Cache(str(data_dir / "listing-cache"))

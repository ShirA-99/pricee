import diskcache

from app.adapters.base import SearchQuery
from app.adapters.cache import CachedAdapter
from app.extraction.url_parser import parse_source_url
from app.schemas import Platform
from tests.conftest import FakeAdapter, listing


async def test_search_results_are_reused_until_refresh(tmp_path) -> None:
    inner = FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "1", "Anker power bank", "99.00")])
    with diskcache.Cache(str(tmp_path)) as cache:
        adapter = CachedAdapter(inner, cache, ttl_seconds=3600)
        first = await adapter.search(SearchQuery("anker power bank"))
        second = await adapter.search(SearchQuery("Anker Power Bank"))  # same query after normalising
        assert first == second and len(inner.queries) == 1
        await adapter.search(SearchQuery("anker power bank", refresh=True))
        assert len(inner.queries) == 2


async def test_empty_results_are_not_cached(tmp_path) -> None:
    inner = FakeAdapter(Platform.LAZADA, [])
    with diskcache.Cache(str(tmp_path)) as cache:
        adapter = CachedAdapter(inner, cache, ttl_seconds=3600)
        await adapter.search(SearchQuery("x"))
        await adapter.search(SearchQuery("x"))
        assert len(inner.queries) == 2


async def test_product_is_cached(tmp_path) -> None:
    source = listing(Platform.LAZADA, "7", "Anker", "99.00")
    inner = FakeAdapter(Platform.LAZADA, source=source)
    parsed = parse_source_url("https://www.lazada.com.my/products/pdp-i7.html", ["lazada.com.my"])
    with diskcache.Cache(str(tmp_path)) as cache:
        adapter = CachedAdapter(inner, cache, ttl_seconds=3600)
        assert await adapter.get_product(parsed) == source
        inner.source = None  # a second call would now fail if it reached the adapter
        assert await adapter.get_product(parsed) == source

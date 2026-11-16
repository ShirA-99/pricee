"""Smoke tests against the real marketplaces. Opt-in: `pytest -m live` (needs Chromium installed)."""

import pytest

from app.adapters.aliexpress import AliExpressAdapter
from app.adapters.base import SearchQuery
from app.adapters.browser import BrowserPool
from app.adapters.lazada import LazadaAdapter
from app.extraction.url_parser import parse_source_url

pytestmark = pytest.mark.live

# One representative query per in-scope category (Doc II App. B.1).
QUERIES = ["anker power bank 10000mah", "cotton oversized t-shirt", "kitchen dish drying rack", "hada labo lotion"]


@pytest.fixture
async def browser(tmp_path):
    pool = BrowserPool(tmp_path / "profile")
    yield pool
    await pool.close()


@pytest.mark.parametrize("adapter_cls", [LazadaAdapter, AliExpressAdapter])
@pytest.mark.parametrize("query", QUERIES)
async def test_search_returns_priced_listings(browser, adapter_cls, query) -> None:
    listings = await adapter_cls(browser).search(SearchQuery(query, limit=5))
    assert listings, f"{adapter_cls.__name__} returned nothing for {query!r}"
    assert all(item.price > 0 and item.title and item.product_url for item in listings)


async def test_lazada_product_page(browser) -> None:
    adapter = LazadaAdapter(browser)
    [hit] = await adapter.search(SearchQuery("anker power bank", limit=1))
    parsed = parse_source_url(hit.product_url, ["lazada.com.my"])
    product = await adapter.get_product(parsed)
    assert product.product_id == hit.product_id and product.price > 0

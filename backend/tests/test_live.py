"""Smoke tests against the real marketplaces. Opt-in: `pytest -m live` (needs Google Chrome installed)."""

import os
from pathlib import Path

import pytest

from app.adapters.aliexpress import AliExpressAdapter
from app.adapters.base import SearchQuery
from app.adapters.browser import BrowserPool
from app.adapters.lazada import LazadaAdapter
from app.adapters.shopee import ShopeeAdapter
from app.adapters.taobao import TaobaoAdapter
from app.adapters.tiktok import TikTokAdapter
from app.config import settings
from app.extraction.url_parser import parse_source_url

pytestmark = pytest.mark.live

# One representative query per in-scope category (Doc II App. B.1).
QUERIES = ["anker power bank 10000mah", "cotton oversized t-shirt", "kitchen dish drying rack", "hada labo lotion"]


@pytest.fixture
async def browser(tmp_path):
    pool = BrowserPool(tmp_path / "profile", channel=settings.browser_channel)  # the same Chrome the app uses
    yield pool
    await pool.close()


@pytest.mark.parametrize("adapter_cls", [LazadaAdapter, AliExpressAdapter])
@pytest.mark.parametrize("query", QUERIES)
async def test_search_returns_priced_listings(browser, adapter_cls, query) -> None:
    listings = await adapter_cls(browser).search(SearchQuery(query, limit=5))
    assert listings, f"{adapter_cls.__name__} returned nothing for {query!r}"
    assert all(item.price > 0 and item.title and item.product_url for item in listings)


@pytest.fixture
async def chrome():
    """The logged-in Chrome from scripts/start_chrome.py; Shopee/Taobao tests skip without it."""
    url = os.environ.get("PRICEE_BROWSER_CDP_URL")
    if not url:
        pytest.skip("set PRICEE_BROWSER_CDP_URL and run scripts/start_chrome.py to test Shopee/Taobao")
    pool = BrowserPool(Path("unused"), cdp_url=url)
    yield pool
    await pool.close()


@pytest.mark.parametrize("adapter_cls", [ShopeeAdapter, TaobaoAdapter, TikTokAdapter])
async def test_logged_in_search(chrome, adapter_cls) -> None:
    listings = await adapter_cls(chrome).search(SearchQuery("anker power bank 10000mah", limit=5))
    assert listings and all(item.price > 0 for item in listings)


async def test_shopee_product_page(chrome) -> None:
    adapter = ShopeeAdapter(chrome)
    [hit] = await adapter.search(SearchQuery("anker power bank", limit=1))
    product = await adapter.get_product(parse_source_url(hit.product_url, ["shopee.com.my"]))
    assert product.product_id == hit.product_id and product.price > 0


async def test_lazada_product_page(browser) -> None:
    adapter = LazadaAdapter(browser)
    [hit] = await adapter.search(SearchQuery("anker power bank", limit=1))
    parsed = parse_source_url(hit.product_url, ["lazada.com.my"])
    product = await adapter.get_product(parsed)
    assert product.product_id == hit.product_id and product.price > 0


async def test_tiktok_product_page_and_reviews(chrome) -> None:
    adapter = TikTokAdapter(chrome)
    [hit] = await adapter.search(SearchQuery("anker power bank", limit=1))
    product = await adapter.get_product(parse_source_url(hit.product_url, ["shop.tiktok.com"]))
    assert product.product_id == hit.product_id and product.price > 0
    reviews = await adapter.get_reviews(product)
    assert reviews.count >= len(reviews.reviews)

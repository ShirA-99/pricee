"""TikTok Shop connector: parsing real shop.tiktok.com/my page data (captured 28 Nov 2026), links, shipping."""

import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.adapters.base import AdapterError
from app.adapters.tiktok import parse_product, parse_reviews, parse_search
from app.config import Settings
from app.cost.shipping import ShippingRules
from app.extraction.url_parser import InvalidSourceUrl, parse_source_url, resolve_source_url
from app.schemas import Currency, Platform

FIXTURES = Path(__file__).parent / "fixtures"
DOMAINS = Settings().allowed_source_domains


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_search_uses_the_price_the_page_shows() -> None:
    listings = parse_search(load("tiktok_search.json"), limit=10)
    assert len(listings) == 8 and all(item.platform == Platform.TIKTOK for item in listings)
    first = listings[0]
    assert first.product_id == "1735471689831384245"
    # card: sale_price 380.17 (shown on the product page), single_product_price 447.26, origin 515
    assert first.price == Decimal("380.17") and first.original_price == Decimal("515.00")
    assert first.currency == Currency.MYR and first.rating == 4.9 and first.rating_count == 83
    assert first.sold_count == 448 and first.ships_locally and first.image_url.startswith("https://")
    assert first.product_url == "https://shop.tiktok.com/my/pdp/1735471689831384245"
    assert "Anker" in first.title


def test_new_customer_prices_are_not_counted() -> None:
    state = load("tiktok_search.json")
    page = next(iter(state["loaderData"].values()))
    products = page["page_config"]["components_map"][0]["component_data"]["products"]
    info = products[0]["product_price_info"]
    info.update(sale_price_decimal="1.44", origin_price_decimal="100", discount_decimal="0.99",
                single_product_price_decimal="21.59")
    assert parse_search(state, limit=1)[0].price == Decimal("21.59")


def test_search_respects_limit_and_requires_the_search_component() -> None:
    assert len(parse_search(load("tiktok_search.json"), limit=3)) == 3
    with pytest.raises(AdapterError):
        parse_search({"loaderData": {}}, limit=3)


def test_product_page() -> None:
    item = parse_product(load("tiktok_product.json"))
    assert item.product_id == "1729776931811526101"
    assert item.price == Decimal("57.93") and item.original_price == Decimal("100.30")
    assert item.shipping_fee == Decimal("4.40")  # "From RM4.40 shipping", observed, not estimated
    assert item.rating == 4.9 and item.rating_count == 7658 and item.sold_count == 150067
    assert (item.delivery_min_days, item.delivery_max_days) == (1, 3)
    assert item.seller == "ProDiet Malaysia" and item.brand_model == "ProDiet"
    assert item.has_variants is False  # four flavours, one price
    assert item.category is None  # pet food is outside the four in-scope categories


def test_product_reviews_from_the_page() -> None:
    reviews = parse_reviews(load("tiktok_product.json"))
    assert reviews.platform == Platform.TIKTOK and reviews.count == 7658 and reviews.rating == 4.9
    assert 0 < len(reviews.reviews) <= 5
    assert all(1 <= r.rating <= 5 and r.text for r in reviews.reviews)


@pytest.mark.parametrize("url, product_id", [
    ("https://shop.tiktok.com/my/pdp/prodiet-8kg-cat-food/1729776931811526101", "1729776931811526101"),
    ("shop.tiktok.com/my/pdp/1732952372000490551?source=ecommerce_mall", "1732952372000490551"),
    ("https://www.tiktok.com/view/product/1729776931811526101?region=MY&u_code=abc", "1729776931811526101"),
])
def test_tiktok_links(url: str, product_id: str) -> None:
    parsed = parse_source_url(url, DOMAINS)
    assert parsed.platform == Platform.TIKTOK and parsed.product_id == product_id
    assert parsed.canonical_url == parsed.url == f"https://shop.tiktok.com/my/pdp/{product_id}"


def test_tiktok_video_link_is_refused() -> None:
    with pytest.raises(InvalidSourceUrl, match="TikTok Shop product"):
        parse_source_url("https://www.tiktok.com/@shop/video/7300000000000000000", DOMAINS)


async def test_share_link_resolved_through_redirects() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "vt.tiktok.com":
            return httpx.Response(302, headers={"location": "https://www.tiktok.com/view/product/1729776931811526101?x=1"})
        if request.url.path.startswith("/view/product"):
            return httpx.Response(302, headers={"location": "https://www.tiktok.com/download?from=share"})
        return httpx.Response(200, text="get the app")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        parsed = await resolve_source_url("https://vt.tiktok.com/ZSabc123/", DOMAINS, client)
    assert parsed.platform == Platform.TIKTOK and parsed.product_id == "1729776931811526101"


def test_tiktok_shipping_estimate_is_domestic() -> None:
    assert ShippingRules.load().estimate_myr(Platform.TIKTOK, "electronics", None) == Decimal("4.90")

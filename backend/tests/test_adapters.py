"""Connector parsing against responses captured from the live sites (tests/fixtures)."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.adapters import aliexpress, lazada
from app.adapters.base import AdapterError
from app.schemas import Currency, Platform

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_lazada_search() -> None:
    listings = lazada.parse_search(load("lazada_search.json"), limit=10)
    assert len(listings) == 6
    first = listings[0]
    assert first.platform == Platform.LAZADA and first.product_id == "14930611673"
    assert (first.price, first.original_price) == (Decimal("99.00"), Decimal("139.00"))
    assert first.brand_model == "Anker" and first.category == "electronics"
    # the price shown is the cheapest variant's, so the link opens that exact variant
    assert first.product_url == "https://www.lazada.com.my/products/pdp-i14930611673-s128336379210.html"
    assert first.shipping_fee is None  # not on search results → estimated later
    assert listings[-1].original_price is None


def test_lazada_verification_check_is_reported() -> None:
    blocked = {"ret": ["FAIL_SYS_USER_VALIDATE", "RGV587_ERROR::SM::"], "data": {"url": "https://…/punish"}}
    with pytest.raises(AdapterError, match="verification check"):
        lazada.parse_search(blocked, limit=5)


def test_lazada_search_respects_limit() -> None:
    assert len(lazada.parse_search(load("lazada_search.json"), limit=2)) == 2


def test_lazada_product_page() -> None:
    listing = lazada.parse_product(load("lazada_product.json"))
    assert listing.product_id == "14931178485"
    assert (listing.price, listing.original_price) == (Decimal("219.00"), Decimal("269.00"))
    assert listing.shipping_fee == Decimal("4.90")
    assert listing.product_url.endswith("pdp-i14931178485-s128336167626.html")
    assert listing.specifications == {"variant": "Black"}
    assert listing.image_url and listing.image_url.startswith("https://")


def test_lazada_product_falls_back_to_tracking_price() -> None:
    raw = load("lazada_product.json")
    raw["salePrice"] = None
    raw["originalPrice"] = None
    listing = lazada.parse_product(raw)
    assert listing.price == Decimal("269.00") and listing.original_price is None


def test_lazada_delivery_fee() -> None:
    assert lazada.parse_delivery_fee("Standard,with shipping fee RM4.90") == Decimal("4.90")
    assert lazada.parse_delivery_fee("Standard Delivery\nFree Shipping") == Decimal(0)
    assert lazada.parse_delivery_fee("Express RM12.00\nStandard RM4.90") == Decimal("4.90")
    assert lazada.parse_delivery_fee("") is None


def test_aliexpress_search_skips_new_user_deals() -> None:
    items = load("aliexpress_items.json")
    listings = aliexpress.parse_search(items, limit=20)
    ids = {item.product_id for item in listings}
    assert len(items) == 8 and len(listings) == 5
    assert "1005012232932744" not in ids  # welcome deal
    first = listings[0]
    assert first.currency == Currency.MYR
    assert (first.price, first.original_price) == (Decimal("473.15"), Decimal("525.72"))
    assert first.product_url == "https://www.aliexpress.com/item/1005013590552482.html"


def test_aliexpress_search_slug_is_url_safe() -> None:
    assert aliexpress.search_slug("Anker Zolo 10000mAh/20000mAh USB-C") == "anker-zolo-10000mah-20000mah-usb-c"
    assert aliexpress.search_slug("充电宝") == "product"


def test_aliexpress_free_shipping_is_observed() -> None:
    listings = {item.product_id: item for item in aliexpress.parse_search(load("aliexpress_items.json"), limit=20)}
    assert listings["1005009793913709"].shipping_fee == Decimal(0)
    assert listings["1005013590552482"].shipping_fee is None

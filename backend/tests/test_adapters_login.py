"""Shopee and Taobao parsing against responses captured from the live sites (logged-in session)."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.adapters import shopee, taobao
from app.adapters.base import AdapterError
from app.cost.landed import compute_landed_cost
from app.schemas import Currency, Platform

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_shopee_search_rebuilds_pre_voucher_price() -> None:
    listings = shopee.parse_search(load("shopee_search.json"), limit=10)
    assert len(listings) == 5
    zolo = listings[0]
    assert zolo.platform == Platform.SHOPEE and zolo.product_id == "26061945620"
    # card shows RM99.00 "final price" = RM110.00 − RM11.00 shop voucher
    assert (zolo.price, zolo.original_price) == (Decimal("110.00"), Decimal("135.00"))
    [voucher] = zolo.shop_vouchers
    assert (voucher.amount, voucher.min_spend) == (Decimal("11.00"), Decimal("50.00"))
    assert zolo.product_url == "https://shopee.com.my/product/1067124434/26061945620"
    assert zolo.image_url and zolo.image_url.startswith("https://down-my.img.susercontent.com/file/")
    assert zolo.brand_model == "Anker"


def test_shopee_voucher_is_applied_once() -> None:
    zolo = shopee.parse_search(load("shopee_search.json"), limit=1)[0]
    cost = compute_landed_cost(zolo, Decimal("0.08"), Decimal("0"), shipping_estimated=True)
    assert cost.after_discount_myr == Decimal("99.00")  # what Shopee itself displays


def test_shopee_product_page() -> None:
    product = shopee.parse_product(load("shopee_product.json"))
    assert product.product_id == "26061945620"
    assert (product.price, product.original_price) == (Decimal("110.00"), Decimal("135.00"))
    assert product.shipping_fee == Decimal("5.19")
    assert product.has_variants  # RM110–RM143 across variants
    assert product.category == "electronics" and product.specifications
    # percentage voucher (15 %) is valued at this price: RM16.50, but its min spend isn't met
    assert {(v.amount, v.min_spend) for v in product.shop_vouchers} == {
        (Decimal("11.00"), Decimal("50.00")), (Decimal("10.00"), Decimal("30.00")),
        (Decimal("16.50"), Decimal("120.00")),
    }
    cost = compute_landed_cost(product, Decimal("0.08"), product.shipping_fee, shipping_estimated=False)
    assert cost.voucher_myr == Decimal("11.00")


def test_shopee_session_errors_explain_what_to_do() -> None:
    with pytest.raises(AdapterError, match="login or a verification check"):
        shopee.parse_search({"error": 90309999}, limit=5)


def test_taobao_search() -> None:
    payload = taobao.parse_jsonp((FIXTURES / "taobao_search.jsonp").read_text(encoding="utf-8"))
    listings = taobao.parse_search(payload, limit=10)
    assert len(listings) == 5
    first = listings[0]
    assert first.currency == Currency.CNY and first.price == Decimal("699.00")
    assert "<span" not in first.title and first.title.startswith("【3C认证可上飞机】Anker")
    assert first.product_url == "https://item.taobao.com/item.htm?id=850826962673"
    assert first.category == "electronics"  # from the Chinese title (充电宝)
    assert first.shipping_fee is None  # forwarder shipping is always estimated


def test_taobao_blocked_responses_are_recognised() -> None:
    assert taobao.is_blocked({"ret": ["FAIL_SYS_SESSION_EXPIRED::Session过期"]})
    assert not taobao.is_blocked({"ret": ["SUCCESS::调用成功"]})
    assert taobao.parse_jsonp('{"ret": []}') == {"ret": []}

"""Trust and delivery fields read from real search responses (fixtures captured from each marketplace)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.adapters import aliexpress, lazada, shopee, taobao
from app.extraction.trust import days_until, delivery_days, in_malaysia, parse_count
from app.schemas import Platform

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parse_count() -> None:
    assert parse_count("643 sold") == 643
    assert parse_count("1.2K sold") == 1200
    assert parse_count("300+人付款") == 300
    assert parse_count("1万+人付款") == 10000
    assert parse_count("10,000+ sold") == 10000
    assert parse_count("") is None and parse_count(None) is None and parse_count(15) == 15


def test_locations_and_delivery_rules() -> None:
    assert in_malaysia("Selangor") and in_malaysia("W.P. Kuala Lumpur") and in_malaysia("Wp Kuala Lumpur")
    assert in_malaysia("Pulau Pinang") and not in_malaysia("Hong Kong") and not in_malaysia("China")
    assert in_malaysia(None) is None
    assert delivery_days(Platform.LAZADA, True) == (2, 5)
    assert delivery_days(Platform.TAOBAO, False) == (10, 20)
    assert delivery_days(Platform.ALIEXPRESS, False, choice=True) == (5, 10)
    now = datetime(2026, 11, 17, tzinfo=UTC)
    assert days_until(int(now.timestamp()) + 36 * 3600, now) == 2 and days_until(None) is None


def test_shopee_trust_fields() -> None:
    mall, plain = shopee.parse_search(load("shopee_search_trust.json"), 10)
    assert mall.official_store == "Shopee Mall"
    assert mall.rating and 0 < mall.rating <= 5 and mall.sold_count is not None
    assert mall.ships_from and mall.ships_locally is True
    assert mall.delivery_min_days and mall.delivery_max_days and mall.delivery_min_days <= mall.delivery_max_days
    assert plain.official_store in (None, "Preferred")


def test_lazada_trust_fields() -> None:
    lazmall, overseas = lazada.parse_search(load("lazada_search_trust.json"), 10)
    assert lazmall.official_store == "LazMall" and lazmall.ships_locally is True
    assert lazmall.rating and lazmall.rating_count and lazmall.sold_count
    assert (lazmall.delivery_min_days, lazmall.delivery_max_days) == (2, 5)
    assert overseas.ships_from == "Hong Kong" and overseas.ships_locally is False
    assert (overseas.delivery_min_days, overseas.delivery_max_days) == (7, 14)


def test_taobao_trust_fields() -> None:
    tmall, other = taobao.parse_search(load("taobao_search_trust.json"), 10)
    assert tmall.official_store == "Tmall" and other.official_store is None
    assert tmall.sold_count and tmall.ships_locally is False
    assert (tmall.delivery_min_days, tmall.delivery_max_days) == (10, 20)


def test_aliexpress_trust_fields() -> None:
    first, _ = aliexpress.parse_search(load("aliexpress_items_trust.json"), 10)
    assert first.rating and first.sold_count and first.ships_locally is False
    assert first.delivery_min_days in (5, 7)


def test_old_fixtures_still_parse_without_trust_fields() -> None:
    listings = shopee.parse_search(load("shopee_search.json"), 10)
    assert listings and listings[0].rating is None and listings[0].official_store is None

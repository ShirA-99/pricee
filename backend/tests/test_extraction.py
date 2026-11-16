from decimal import Decimal

from app.extraction.normalizer import infer_category, parse_money
from app.extraction.vouchers import parse_vouchers


def test_parse_money() -> None:
    assert parse_money("RM1,299.5") == Decimal("1299.50")
    assert parse_money("MYR 268.48") == Decimal("268.48")
    assert parse_money(99) == Decimal("99.00")
    assert parse_money("Free") is None and parse_money(None) is None


def test_infer_category() -> None:
    assert infer_category("Anker 10000mAh Power Bank") == "electronics"
    assert infer_category("Hada Labo Hydrating Lotion 170ml") == "beauty"
    assert infer_category("Kitchen Dish Drying Rack") == "household"
    assert infer_category("Oversized Cotton T-Shirt") == "fashion"
    assert infer_category("Something else") is None


def test_parse_vouchers() -> None:
    text = "Store Vouchers\nRM5 off min. spend RM50\nCollect\nRM15 OFF Min. Spend RM150\n10% off capped at RM20"
    vouchers = parse_vouchers(text)
    assert [(v.amount, v.min_spend) for v in vouchers] == [
        (Decimal(5), Decimal(50)),
        (Decimal(15), Decimal(150)),
    ]


def test_voucher_without_minimum_spend() -> None:
    [voucher] = parse_vouchers("RM3 off")
    assert voucher.min_spend == 0

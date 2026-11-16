from decimal import Decimal

from app.cost.landed import LandedCostEngine, compute_landed_cost
from app.cost.shipping import ShippingRules
from app.schemas import Currency, Platform, ShopVoucher
from tests.conftest import listing

SST = Decimal("0.08")


def test_matches_mockup_breakdown() -> None:
    # Taobao row of the hi-fi mock-up: 368.12 − 19.56 = 348.56, SST 27.88, shipping 45.00 → 421.44
    item = listing(Platform.TAOBAO, "1", "AirPods Pro 2", "348.56", original_price=Decimal("368.12"))
    cost = compute_landed_cost(item, SST, Decimal("45.00"), shipping_estimated=True)
    assert cost.item_price_myr == Decimal("368.12")
    assert cost.discount_myr == Decimal("19.56")
    assert cost.after_discount_myr == Decimal("348.56")
    assert cost.sst_myr == Decimal("27.88")
    assert cost.total_myr == Decimal("421.44")


def test_components_add_up_to_total() -> None:
    item = listing(Platform.SHOPEE, "1", "x", "739.00", original_price=Decimal("799.00"))
    cost = compute_landed_cost(item, SST, Decimal("12.00"), shipping_estimated=False)
    assert cost.total_myr == (
        cost.item_price_myr - cost.discount_myr - cost.voucher_myr + cost.sst_myr + cost.shipping_myr
    )
    assert cost.total_myr == Decimal("810.12")  # Shopee row of the mock-up


def test_foreign_currency_is_converted_before_rounding() -> None:
    item = listing(Platform.TAOBAO, "1", "x", "100.00", currency=Currency.CNY)
    cost = compute_landed_cost(item, SST, Decimal("0"), True, fx_rate=Decimal("0.6519"))
    assert cost.item_price_myr == Decimal("65.19")
    assert cost.sst_myr == Decimal("5.22")  # 65.19 × 0.08 = 5.2152


def test_voucher_requires_min_spend() -> None:
    vouchers = [ShopVoucher(amount=Decimal("5"), min_spend=Decimal("50")),
                ShopVoucher(amount=Decimal("15"), min_spend=Decimal("100"))]
    below = listing(Platform.SHOPEE, "1", "x", "60.00", shop_vouchers=vouchers)
    above = listing(Platform.SHOPEE, "2", "x", "120.00", shop_vouchers=vouchers)
    assert compute_landed_cost(below, SST, Decimal(0), True).voucher_myr == Decimal("5.00")
    assert compute_landed_cost(above, SST, Decimal(0), True).voucher_myr == Decimal("15.00")


def test_voucher_never_exceeds_price() -> None:
    item = listing(Platform.SHOPEE, "1", "x", "3.00", shop_vouchers=[ShopVoucher(amount=Decimal("5"))])
    cost = compute_landed_cost(item, SST, Decimal(0), True)
    assert cost.after_discount_myr == Decimal("0.00")


async def test_engine_uses_observed_shipping_when_shown(fx) -> None:
    engine = LandedCostEngine(fx, ShippingRules.load(), SST)
    shown = await engine.calculate(listing(Platform.LAZADA, "1", "x", "10.00", shipping_fee=Decimal("3.50")))
    estimated = await engine.calculate(listing(Platform.LAZADA, "2", "x", "10.00"))
    assert (shown.shipping_myr, shown.shipping_estimated) == (Decimal("3.50"), False)
    assert estimated.shipping_estimated is True
    assert shown.fx is None


async def test_engine_converts_taobao_and_reports_rate(fx) -> None:
    engine = LandedCostEngine(fx, ShippingRules.load(), SST)
    cost = await engine.calculate(listing(Platform.TAOBAO, "1", "x", "100.00", currency=Currency.CNY,
                                          category="electronics"))
    assert cost.fx is not None and cost.fx.rate == Decimal("0.651890")
    assert cost.item_price_myr == Decimal("65.19")
    # 0.3 kg → first kg only: 12.00 forwarder + 6 CNY China delivery (3.91)
    assert cost.shipping_myr == Decimal("15.91")

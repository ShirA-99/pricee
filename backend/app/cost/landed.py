"""True landed cost in MYR (FR: item price − public discount − shop voucher + SST + shipping)."""

from decimal import ROUND_HALF_UP, Decimal

from app.cost.fx import FxService
from app.cost.shipping import ShippingRules
from app.schemas import Currency, LandedCost, Platform, ProductListing

CENT = Decimal("0.01")


def to_cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def best_voucher(listing: ProductListing) -> Decimal:
    """Largest public shop voucher whose minimum spend the sale price meets, in listing currency."""
    eligible = [v.amount for v in listing.shop_vouchers if listing.price >= v.min_spend]
    return max(eligible, default=Decimal(0))


def compute_landed_cost(
    listing: ProductListing,
    sst_rate: Decimal,
    shipping_myr: Decimal,
    shipping_estimated: bool,
    fx_rate: Decimal = Decimal(1),
) -> LandedCost:
    """Pure calculation; every component is rounded to RM0.01 before it is summed so the breakdown adds up."""
    original = listing.original_price if listing.original_price is not None else listing.price
    item_myr = to_cents(max(original, listing.price) * fx_rate)
    sale_myr = to_cents(listing.price * fx_rate)
    discount_myr = item_myr - sale_myr
    voucher_myr = min(to_cents(best_voucher(listing) * fx_rate), sale_myr)
    after_discount = sale_myr - voucher_myr
    sst = to_cents(after_discount * sst_rate)
    shipping = to_cents(shipping_myr)
    return LandedCost(
        currency_in=listing.currency,
        item_price_myr=item_myr,
        discount_myr=discount_myr,
        voucher_myr=voucher_myr,
        after_discount_myr=after_discount,
        sst_rate=sst_rate,
        sst_myr=sst,
        shipping_myr=shipping,
        shipping_estimated=shipping_estimated,
        total_myr=after_discount + sst + shipping,
    )


class LandedCostEngine:
    def __init__(self, fx: FxService, shipping: ShippingRules, sst_rate: Decimal) -> None:
        self._fx = fx
        self._shipping = shipping
        self._sst_rate = sst_rate

    async def calculate(self, listing: ProductListing) -> LandedCost:
        """Raises FxUnavailable when a foreign-currency listing cannot be converted."""
        rate = await self._fx.to_myr(listing.currency)
        if listing.shipping_fee is not None:
            shipping, estimated = listing.shipping_fee * rate.rate, False
        else:
            cny = (await self._fx.to_myr(Currency.CNY)).rate if listing.platform == Platform.TAOBAO else None
            shipping, estimated = self._shipping.estimate_myr(listing.platform, listing.category, cny), True
        cost = compute_landed_cost(listing, self._sst_rate, shipping, estimated, rate.rate)
        if listing.currency != Currency.MYR:
            cost.fx = rate
        return cost

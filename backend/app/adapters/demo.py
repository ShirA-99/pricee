"""Demo adapters with fixture data (PRICEE_DEMO_MODE=true).

For UI development and as a presentation fallback when marketplaces block scraping. Never enabled by
default; every listing title is prefixed so demo data can't be mistaken for live prices.
"""

import asyncio
from decimal import Decimal

from app.adapters.base import PlatformAdapter, SearchQuery
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Currency, Platform, ProductListing, ShopVoucher, utcnow

TITLE = "Apple AirPods Pro 2nd Generation (USB-C) Wireless Earbuds Active Noise Cancellation"
SPECS = {"connectivity": "Bluetooth 5.3", "charging": "USB-C", "noise cancellation": "Active"}


def _listing(platform: Platform, product_id: str, url: str, price: str, original: str | None = None,
             currency: Currency = Currency.MYR, shipping: str | None = None, title: str = TITLE,
             vouchers: list[ShopVoucher] | None = None, brand_model: str | None = "Apple AirPods Pro 2",
             specs: dict[str, str] = SPECS) -> ProductListing:
    return ProductListing(
        platform=platform,
        product_id=product_id,
        title=f"[DEMO] {title}",
        product_url=url,
        price=Decimal(price),
        original_price=Decimal(original) if original else None,
        currency=currency,
        shipping_fee=Decimal(shipping) if shipping else None,
        shop_vouchers=vouchers or [],
        brand_model=brand_model,
        specifications=specs,
        category="electronics",
        seller=f"Demo {platform.value} store",
    )


FIXTURES: dict[Platform, list[ProductListing]] = {
    Platform.SHOPEE: [_listing(Platform.SHOPEE, "22000000001", "https://shopee.com.my/product/1000001/22000000001",
                               "739.00", "799.00", shipping="12.00")],
    Platform.LAZADA: [_listing(Platform.LAZADA, "3456789012", "https://www.lazada.com.my/products/pdp-i3456789012.html",
                               "779.00", "829.00", shipping="10.00")],
    Platform.TAOBAO: [
        _listing(Platform.TAOBAO, "700000000001", "https://item.taobao.com/item.htm?id=700000000001",
                 "573.00", "605.00", currency=Currency.CNY),
        _listing(Platform.TAOBAO, "700000000002", "https://item.taobao.com/item.htm?id=700000000002", "89.00",
                 currency=Currency.CNY, title="Wireless Bluetooth Earphone 5.3 TWS Pro Earbuds Noise Cancelling",
                 brand_model=None, specs={"connectivity": "Bluetooth 5.3", "charging": "Micro USB"}),
    ],
    Platform.ALIEXPRESS: [_listing(Platform.ALIEXPRESS, "1005000000001",
                                   "https://www.aliexpress.com/item/1005000000001.html", "105.16", "120.18",
                                   currency=Currency.USD, shipping="8.00",
                                   vouchers=[ShopVoucher(amount=Decimal("3"), min_spend=Decimal("100"))])],
    Platform.TIKTOK: [_listing(Platform.TIKTOK, "1729000000001",
                               "https://shop.tiktok.com/view/product/1729000000001?region=MY",
                               "759.00", "789.00", shipping="14.00")],
}

DELAYS = {Platform.SHOPEE: 0.6, Platform.LAZADA: 1.2, Platform.TAOBAO: 2.4, Platform.ALIEXPRESS: 1.8,
          Platform.TIKTOK: 3.0}


class DemoAdapter(PlatformAdapter):
    def __init__(self, platform: Platform) -> None:
        self.platform = platform  # type: ignore[misc]

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        await asyncio.sleep(DELAYS[self.platform])
        return [_fresh(item) for item in FIXTURES[self.platform]]

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        await asyncio.sleep(0.4)
        return _fresh(FIXTURES[source.platform][0])


def _fresh(item: ProductListing) -> ProductListing:
    return item.model_copy(deep=True, update={"retrieved_at": utcnow()})


def demo_adapters() -> dict[Platform, PlatformAdapter]:
    return {platform: DemoAdapter(platform) for platform in Platform}

"""AliExpress connector (public search page through Playwright, Malaysia region and MYR prices).

The search page embeds its results in `window._dida_config_._init_data_`. Prices are those shown to a
shopper in Malaysia. New-user "welcome deal" items are skipped: that price only applies to new accounts.
"""

from decimal import Decimal
from typing import Any
from urllib.parse import quote, unquote

from app.adapters.base import PlatformAdapter, SearchQuery
from app.adapters.browser import BrowserPool
from app.extraction.normalizer import infer_category, parse_money
from app.schemas import Currency, Platform, ProductListing

SEARCH_URL = "https://www.aliexpress.com/w/wholesale-{query}.html?shipCountry=my"

READ_ITEMS_JS = """() => {
  const init = window._dida_config_ && window._dida_config_._init_data_;
  const mods = init && init.data && init.data.data && init.data.data.root && init.data.data.root.fields
               && init.data.data.root.fields.mods;
  return (mods && mods.itemList && mods.itemList.content) || null;
}"""


def _texts(item: dict[str, Any]) -> list[tuple[str, str]]:
    """(selling point id, text) pairs from an item card."""
    pairs = []
    for point in item.get("sellingPoints") or []:
        for material in point.get("materials") or []:
            if material.get("type") == "TEXT":
                pairs.append((point.get("sellingPointTagId", ""), material.get("value", "")))
    return pairs


def _original_price(item: dict[str, Any], currency: str) -> Decimal | None:
    # pdp_npi looks like "6@dis!MYR!596.36!268.48!..." → currency, original price, sale price
    npi = unquote(((item.get("trace") or {}).get("pdpParams") or {}).get("pdp_npi", ""))
    parts = npi.split("!")
    if len(parts) > 3 and parts[1] == currency:
        return parse_money(parts[2])
    return None


def parse_search(items: list[dict[str, Any]], limit: int) -> list[ProductListing]:
    listings: list[ProductListing] = []
    for item in items:
        sale = ((item.get("prices") or {}).get("salePrice")) or {}
        product_id = item.get("productId")
        if not product_id or sale.get("minPrice") is None:
            continue
        texts = _texts(item)
        if any(tag.startswith("welcomedeal") for tag, _ in texts):
            continue
        try:
            currency = Currency(sale.get("currencyCode", "USD"))
        except ValueError:
            continue
        price = parse_money(sale["minPrice"])
        original = _original_price(item, currency.value)
        title = (item.get("title") or {}).get("displayTitle", "")
        image = ((item.get("image") or {}).get("imgUrl")) or None
        free_shipping = any("free shipping" in text.lower() for _, text in texts)
        listings.append(ProductListing(
            platform=Platform.ALIEXPRESS,
            product_id=str(product_id),
            title=title,
            product_url=f"https://www.aliexpress.com/item/{product_id}.html",
            price=price,
            currency=currency,
            original_price=original if original and price and original > price else None,
            shipping_fee=Decimal(0) if free_shipping else None,
            image_url="https:" + image if image and image.startswith("//") else image,
            category=infer_category(title),
        ))
        if len(listings) >= limit:
            break
    return listings


class AliExpressAdapter(PlatformAdapter):
    platform = Platform.ALIEXPRESS

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        slug = quote("-".join(query.text.split()), safe="-")
        async with self._browser.page() as page:
            await page.goto(SEARCH_URL.format(query=slug), wait_until="domcontentloaded")
            await page.wait_for_function(READ_ITEMS_JS, timeout=15000)
            items = await page.evaluate(READ_ITEMS_JS)
        return parse_search(items or [], query.limit)

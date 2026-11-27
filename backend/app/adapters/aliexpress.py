"""AliExpress connector (public search page through Playwright, Malaysia region and MYR prices).

The search page embeds its results in `window._dida_config_._init_data_`. Prices are those shown to a
shopper in Malaysia. New-user "welcome deal" items are skipped: that price only applies to new accounts.
"""

import asyncio
import re
from decimal import Decimal
from typing import Any
from urllib.parse import unquote

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery, looks_like_check
from app.adapters.browser import BrowserPool
from app.adapters.driver import evaluate_in_page
from app.adapters.reviews import aliexpress_has_reviews, capture_reviews, parse_aliexpress_reviews
from app.extraction.normalizer import infer_category, parse_money
from app.extraction.trust import delivery_days, parse_count
from app.schemas import Currency, Platform, ProductListing, ReviewSet

SEARCH_URL = "https://www.aliexpress.com/w/wholesale-{query}.html?shipCountry=my"
CHECK_MESSAGE = "AliExpress is asking for a verification check in Pricee's Chrome window."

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
        choice = ((item.get("trace") or {}).get("utLogMap") or {}).get("isChoice") == "true"
        fastest, slowest = delivery_days(Platform.ALIEXPRESS, local=False, choice=choice)
        stars = (item.get("evaluation") or {}).get("starRating")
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
            rating=round(float(stars), 2) if stars else None,
            sold_count=parse_count((item.get("trade") or {}).get("tradeDesc")),
            official_store="Choice" if choice else None,
            ships_from="Overseas",
            ships_locally=False,
            delivery_min_days=fastest,
            delivery_max_days=slowest,
        ))
        if len(listings) >= limit:
            break
    return listings


class AliExpressAdapter(PlatformAdapter):
    platform = Platform.ALIEXPRESS

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        async with self._browser.page("aliexpress") as page:
            await page.goto(SEARCH_URL.format(query=search_slug(query.text)), wait_until="domcontentloaded")
            # Polled from Python: in-page waits stall when Chrome throttles a background tab.
            items = None
            for _ in range(30):
                try:
                    items = await evaluate_in_page(page, READ_ITEMS_JS)
                except Exception:  # the page navigated (e.g. to a check) while being read
                    items = None
                if items is not None:
                    break
                await asyncio.sleep(0.5)
            if items is None:
                try:
                    content = await page.content()
                except Exception:
                    content = ""
                if looks_like_check(page.url, content):
                    raise AdapterError(CHECK_MESSAGE, kind="check")
                raise AdapterError("AliExpress search page didn't load in time.")
        return parse_search(items, query.limit)


def search_slug(text: str) -> str:
    """'Anker Zolo 10000mAh/20000mAh' → 'anker-zolo-10000mah-20000mah' (letters, digits and hyphens only)."""
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "product"

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        data = await capture_reviews(self._browser, "aliexpress", listing.product_url,
                                     "mtop.aliexpress.review.pc.list", aliexpress_has_reviews)
        return parse_aliexpress_reviews(data, listing)

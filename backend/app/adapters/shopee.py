"""Shopee Malaysia connector. Needs a logged-in session (attached Chrome, scripts/start_chrome.py).

Search and product pages load their data from Shopee's own JSON calls (`search_items`, `pdp/get_pc`),
which are captured. Shopee amounts are integers scaled by 100000.

The price Shopee displays on search cards already has the recommended shop voucher deducted ("final
price"), so the pre-voucher price is rebuilt and the voucher kept separately; the landed-cost engine then
applies it once, and only when the minimum spend is met.
"""

import asyncio
from decimal import Decimal
from typing import Any
from urllib.parse import quote

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery
from app.adapters.browser import BrowserPool, listening
from app.adapters.reviews import capture_reviews, parse_shopee_reviews, shopee_has_reviews
from app.extraction.normalizer import CENT, infer_category
from app.extraction.trust import days_until, delivery_days, in_malaysia
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Currency, Platform, ProductListing, ReviewSet, ShopVoucher

HOME_URL = "https://shopee.com.my/"
SEARCH_URL = "https://shopee.com.my/search?keyword={query}"
IMAGE_URL = "https://down-my.img.susercontent.com/file/{hash}"
SCALE = Decimal(100000)
BLOCKED_ERRORS = {90309999}  # anti-bot / login required
SESSION_MESSAGE = "Shopee is asking for a login or a verification check in Pricee's Chrome window."
GENERIC_BRANDS = {"", "0", "no brand", "nobrand", "oem", "generic"}


def _money(value: int | str | None) -> Decimal:
    return (Decimal(value or 0) / SCALE).quantize(CENT)


def _brand(name: str | None) -> str | None:
    return name if name and name.strip().lower() not in GENERIC_BRANDS else None


def _check(data: dict[str, Any]) -> None:
    error = data.get("error")
    if error in BLOCKED_ERRORS:
        raise AdapterError(SESSION_MESSAGE, kind="check")
    if error:
        raise AdapterError(f"Shopee couldn't show this right now; the item may have been removed (code {error}).")


def product_url(shop_id: Any, item_id: Any) -> str:
    return f"https://shopee.com.my/product/{shop_id}/{item_id}"


def parse_search(data: dict[str, Any], limit: int) -> list[ProductListing]:
    _check(data)
    listings: list[ProductListing] = []
    for entry in data.get("items") or []:
        item = entry.get("item_data") or {}
        asset = entry.get("item_card_displayed_asset") or {}
        price_info = item.get("item_card_display_price") or {}
        if not item or item.get("is_sold_out") or price_info.get("price") is None or not asset.get("name"):
            continue
        voucher_info = price_info.get("recommended_shop_voucher_info") or {}
        voucher = _money(voucher_info.get("voucher_discount"))
        sale = _money(price_info["price"]) + voucher  # undo the voucher already deducted on the card
        strike = _money(price_info.get("strikethrough_price"))
        title = asset["name"]
        rating = item.get("item_rating") or {}
        counts = rating.get("rating_count") or []
        flags = {flag.get("name") for flag in asset.get("in_title_image_flags") or []}
        location = asset.get("shop_location")
        local = in_malaysia(location)
        eta = item.get("estimated_delivery_time_info") or {}
        fastest, slowest = (days_until(eta.get("min_estimated_delivery_timestamp")),
                            days_until(eta.get("max_estimated_delivery_timestamp")))
        if fastest is None or slowest is None:
            fastest, slowest = delivery_days(Platform.SHOPEE, local)
        listings.append(ProductListing(
            platform=Platform.SHOPEE,
            product_id=str(item["itemid"]),
            title=title,
            product_url=product_url(item["shopid"], item["itemid"]),
            price=sale,
            currency=Currency.MYR,
            original_price=strike if strike > sale else None,
            shop_vouchers=[ShopVoucher(amount=voucher, min_spend=_money(voucher_info.get("min_spend")),
                                       label=voucher_info.get("voucher_code"))] if voucher else [],
            image_url=IMAGE_URL.format(hash=asset["image"]) if asset.get("image") else None,
            brand_model=_brand((item.get("global_brand") or {}).get("display_name")),
            category=infer_category(title),
            seller=(item.get("shop_data") or {}).get("shop_name"),
            rating=round(float(rating["rating_star"]), 2) if rating.get("rating_star") else None,
            rating_count=counts[0] if counts and counts[0] else None,
            sold_count=(item.get("item_card_display_sold_count") or {}).get("historical_sold_count"),
            official_store="Shopee Mall" if "OFFICIAL_SHOP" in flags else "Preferred" if "PREFERRED" in flags
            else None,
            ships_from=location,
            ships_locally=local,
            delivery_min_days=fastest,
            delivery_max_days=slowest,
        ))
        if len(listings) >= limit:
            break
    return listings


def _voucher_value(voucher: dict[str, Any], price: Decimal) -> Decimal:
    """Fixed vouchers are worth their face value; percentage vouchers are valued at this price, capped."""
    if voucher.get("reward_percentage"):
        value = (price * Decimal(voucher["reward_percentage"]) / 100).quantize(CENT)
        cap = _money(voucher.get("reward_cap"))
        return min(value, cap) if cap else value
    return _money(voucher.get("reward_value") or voucher.get("discount_value"))


def parse_product(data: dict[str, Any]) -> ProductListing:
    _check(data)
    detail = data.get("data") or {}
    item = detail.get("item") or {}
    if not item.get("item_id") or not item.get("title"):
        raise AdapterError("Couldn't read this Shopee product.")
    sale = _money(item.get("price") or item.get("price_min"))
    original = _money(item.get("price_before_discount"))

    vouchers = []
    for voucher in detail.get("shop_vouchers") or []:
        amount = _voucher_value(voucher, sale)
        if amount > 0:
            vouchers.append(ShopVoucher(amount=amount, min_spend=_money(voucher.get("min_spend")),
                                        label=voucher.get("voucher_code")))

    fees = [
        _money(channel["price"]["single_value"])
        for channel in (detail.get("product_shipping") or {}).get("ungrouped_channel_infos") or []
        if (channel.get("price") or {}).get("single_value", -1) >= 0
    ]
    specs = {a["name"]: a["value"] for a in item.get("attributes") or [] if a.get("name") and a.get("value")}
    categories = [c.get("display_name", "") for c in item.get("categories") or []]
    title = item["title"]
    return ProductListing(
        platform=Platform.SHOPEE,
        product_id=str(item["item_id"]),
        title=title,
        product_url=product_url(item["shop_id"], item["item_id"]),
        price=sale,
        currency=Currency.MYR,
        original_price=original if original > sale else None,
        shop_vouchers=vouchers,
        shipping_fee=min(fees) if fees else None,
        image_url=IMAGE_URL.format(hash=item["image"]) if item.get("image") else None,
        brand_model=_brand(item.get("brand")),
        specifications=dict(list(specs.items())[:10]),
        category=infer_category(title, *categories),
        seller=(detail.get("shop_detailed") or {}).get("name"),
        has_variants=(item.get("price_min") or 0) != (item.get("price_max") or 0),
    )


class ShopeeAdapter(PlatformAdapter):
    platform = Platform.SHOPEE

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def _capture(self, url: str, needle: str) -> dict[str, Any]:
        """JSON of the first `needle` response, read the moment it arrives: Chrome discards a body once the page
        moves on, so reading it later can fail ("No resource with given identifier")."""
        found: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()

        async def on_response(response) -> None:
            if needle not in response.url or found.done():
                return
            try:
                data = await response.json()
            except Exception:  # discarded or non-JSON body: wait for the next one
                return
            if not found.done():
                found.set_result(data)

        async with self._browser.page("shopee") as page, listening(page, "response", on_response):
            # Arrive the way a shopper does, from Shopee itself, not as a bare deep link with no referrer.
            await page.goto(url, wait_until="domcontentloaded", referer=HOME_URL)
            try:
                return await asyncio.wait_for(found, timeout=15)
            except TimeoutError as exc:
                if "/verify/" in page.url or "login" in page.url:
                    raise AdapterError(SESSION_MESSAGE, kind="check") from exc
                raise AdapterError("Shopee didn't return results in time.") from exc

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        data = await self._capture(SEARCH_URL.format(query=quote(query.text)), "/api/v4/search/search_items")
        return parse_search(data, query.limit)

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        return parse_product(await self._capture(source.url or source.canonical_url, "/api/v4/pdp/get_pc"))

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        data = await capture_reviews(self._browser, "shopee", listing.product_url, "/api/v2/item/get_ratings",
                                     shopee_has_reviews)
        if (data or {}).get("error") in BLOCKED_ERRORS:
            raise AdapterError(SESSION_MESSAGE, kind="check")
        return parse_shopee_reviews(data, listing)

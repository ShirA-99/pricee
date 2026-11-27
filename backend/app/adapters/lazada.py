"""Lazada Malaysia connector (public pages through Playwright; plain HTTP is served an anti-bot page).

Search: the catalogue page loads its results from its own `?ajax=true` JSON, which is captured.
Product: page data from `window.__moduleData__` plus the rendered sale/original price, delivery and
shop-voucher text.
"""

import asyncio
import re
from decimal import Decimal
from typing import Any
from urllib.parse import quote_plus

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery, looks_like_check
from app.adapters.browser import BrowserPool, listening
from app.adapters.driver import DriverTimeout, Page, evaluate_in_page
from app.adapters.reviews import capture_reviews, lazada_has_reviews, parse_lazada_reviews
from app.adapters.taobao import is_blocked  # Lazada runs on the same Alibaba gateway
from app.extraction.normalizer import infer_category, parse_money
from app.extraction.trust import delivery_days, in_malaysia, parse_count
from app.extraction.url_parser import ParsedSourceUrl
from app.extraction.vouchers import parse_vouchers
from app.schemas import Currency, Platform, ProductListing, ReviewSet

SEARCH_URL = "https://www.lazada.com.my/catalog/?q={query}"
GENERIC_BRANDS = {"no brand", "oem", "generic", "none"}
CHECK_MESSAGE = "Lazada is asking for a verification check; complete it in Pricee's Chrome window."

READ_PRODUCT_JS = """() => {
  const f = (window.__moduleData__ && window.__moduleData__.data && window.__moduleData__.data.root
             && window.__moduleData__.data.root.fields) || {};
  const text = (s) => { const el = document.querySelector(s); return el ? el.innerText.trim() : null; };
  return {
    product: f.product || null,
    tracking: f.tracking || null,
    primaryKey: f.primaryKey || null,
    skuGalleries: f.skuGalleries || null,
    skuBase: (f.productOption && f.productOption.skuBase) || null,
    salePrice: text('.pdp-v2-product-price-content-salePrice-amount'),
    originalPrice: text('.pdp-v2-product-price-content-originalPrice-amount'),
    delivery: text('.delivery-v2'),
    shopPromotion: text('.pdp-block__shop_promotion'),
    url: location.href,
  };
}"""


def _https(url: str | None) -> str | None:
    if not url:
        return None
    return "https:" + url if url.startswith("//") else url


def _brand(name: str | None) -> str | None:
    return name if name and name.strip().lower() not in GENERIC_BRANDS else None


def parse_search(data: dict[str, Any], limit: int) -> list[ProductListing]:
    if is_blocked(data):
        raise AdapterError(CHECK_MESSAGE, kind="check")
    listings: list[ProductListing] = []
    for item in data.get("mods", {}).get("listItems", []):
        price = parse_money(item.get("price"))
        if price is None or not item.get("inStock", True):
            continue
        original = parse_money(item.get("originalPrice"))
        item_id = str(item["itemId"])
        # Search shows the cheapest variant's price, so link straight to that variant (sku).
        sku = item.get("skuId")
        location = item.get("location")
        local = in_malaysia(location)
        fastest, slowest = delivery_days(Platform.LAZADA, local)
        rating = parse_money(item.get("ratingScore"))
        lazmall = any(icon.get("bizType") == "lazMall" for icon in item.get("icons") or [])
        listings.append(ProductListing(
            platform=Platform.LAZADA,
            product_id=item_id,
            title=item["name"],
            product_url=f"https://www.lazada.com.my/products/pdp-i{item_id}-s{sku}.html" if sku
            else f"https://www.lazada.com.my/products/pdp-i{item_id}.html",
            price=price,
            currency=Currency.MYR,
            original_price=original if original and original > price else None,
            image_url=_https(item.get("image")),
            brand_model=_brand(item.get("brandName")),
            category=infer_category(item["name"]),
            seller=item.get("sellerName"),
            rating=round(float(rating), 2) if rating else None,
            rating_count=parse_count(item.get("review")) or None,
            sold_count=parse_count(item.get("itemSoldCntShow")),
            official_store="LazMall" if lazmall else None,
            ships_from=location,
            ships_locally=local,
            delivery_min_days=fastest,
            delivery_max_days=slowest,
        ))
        if len(listings) >= limit:
            break
    return listings


_FREE = re.compile(r"free\s*(?:shipping|delivery)", re.IGNORECASE)


def parse_delivery_fee(text: str | None) -> Decimal | None:
    """Standard delivery fee from the 'Delivery Options' block; None when it can't be read."""
    if not text:
        return None
    fees = [parse_money(m) for m in re.findall(r"RM\s?\d[\d,]*(?:\.\d+)?", text)]
    if fees:
        return min(f for f in fees if f is not None)
    return Decimal(0) if _FREE.search(text) else None


def parse_product(raw: dict[str, Any]) -> ProductListing:
    tracking = raw.get("tracking") or {}
    product = raw.get("product") or {}
    key = raw.get("primaryKey") or {}
    item_id = str(key.get("itemId") or tracking.get("pdt_sku"))
    sku_id = key.get("skuId") or tracking.get("pdt_simplesku")
    title = product.get("title") or tracking.get("pdt_name")
    if not item_id or not title:
        raise ValueError("Lazada product data not found on the page")

    sale = parse_money(raw.get("salePrice")) or parse_money(tracking.get("pdt_price"))
    if sale is None:
        raise ValueError("Lazada price not found on the page")
    original = parse_money(raw.get("originalPrice"))

    image = None
    for media in (raw.get("skuGalleries") or {}).get("0", []):
        if media.get("type") == "img":
            image = _https(media.get("src"))
            break
    image = image or _https(tracking.get("pdt_photo"))

    specs: dict[str, str] = {}
    if key.get("skuNames"):
        specs["variant"] = ", ".join(key["skuNames"])

    categories = tracking.get("pdt_category") or []
    return ProductListing(
        platform=Platform.LAZADA,
        product_id=item_id,
        title=title,
        product_url=f"https://www.lazada.com.my/products/pdp-i{item_id}-s{sku_id}.html" if sku_id
        else f"https://www.lazada.com.my/products/pdp-i{item_id}.html",
        price=sale,
        currency=Currency.MYR,
        original_price=original if original and original > sale else None,
        shop_vouchers=parse_vouchers(raw.get("shopPromotion") or ""),
        shipping_fee=parse_delivery_fee(raw.get("delivery")),
        image_url=image,
        brand_model=_brand((product.get("brand") or {}).get("name") or tracking.get("brand_name")),
        specifications=specs,
        category=infer_category(title, *categories),
    )


async def _explain(page: Page, fallback: str) -> AdapterError:
    """A verification (punish/captcha) page is reported as such, so callers know it's a block, not a glitch."""
    try:
        content = await page.content()
    except Exception:
        content = ""
    if looks_like_check(page.url, content):
        return AdapterError(CHECK_MESSAGE, kind="check")
    return AdapterError(fallback)


class LazadaAdapter(PlatformAdapter):
    platform = Platform.LAZADA

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        found: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()

        async def on_response(response) -> None:
            if "ajax=true" not in response.url or found.done():
                return
            try:
                data = await response.json()  # read now: Chrome may discard the body once the page moves on
            except Exception:
                return
            if not found.done():
                found.set_result(data)

        async with self._browser.page("lazada") as page, listening(page, "response", on_response):
            await page.goto(SEARCH_URL.format(query=quote_plus(query.text)), wait_until="domcontentloaded")
            try:
                data = await asyncio.wait_for(found, timeout=15)
            except TimeoutError as exc:
                raise await _explain(page, "Lazada search didn't load in time.") from exc
        return parse_search(data, query.limit)

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        async with self._browser.page("lazada") as page:
            await page.goto(source.url or source.canonical_url, wait_until="domcontentloaded")
            try:
                await page.wait_for_selector(".pdp-v2-product-price-content-salePrice-amount", timeout=8000)
            except DriverTimeout as exc:
                raise await _explain(page, "Lazada product page didn't load in time.") from exc
            try:
                await page.wait_for_selector(".delivery-v2", timeout=2000)
            except Exception:  # delivery block is optional; shipping is estimated without it
                pass
            raw = await evaluate_in_page(page, READ_PRODUCT_JS)
        return parse_product(raw)

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        data = await capture_reviews(self._browser, "lazada", listing.product_url,
                                     "mtop.lazada.review.item.getpcreviewlist", lazada_has_reviews)
        return parse_lazada_reviews(data, listing)

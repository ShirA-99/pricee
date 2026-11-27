"""TikTok Shop Malaysia connector, through the web storefront at shop.tiktok.com/my.

Search (shop.tiktok.com/my/s?q=…) needs a logged-in TikTok account in Pricee's Chrome; product pages
(shop.tiktok.com/my/pdp/<slug>/<id>) also load for logged-out visitors. Both pages are server-rendered: their data
is in the page's own `__MODERN_ROUTER_DATA__` JSON, which is read once the page has loaded.

Prices are in MYR. Search cards carry `sale_price` (the price the product page shows every visitor, after the
seller's own promotion) and `single_product_price`. A few cards show a new-customer price at -90% or more (e.g.
RM1.44 for a RM100 item); like AliExpress' new-user "welcome deals" those aren't counted, and the one-unit price is
used instead.
"""

import json
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import quote_plus

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery
from app.adapters.browser import BrowserPool
from app.adapters.driver import Page, evaluate_in_page
from app.extraction.normalizer import CENT, infer_category
from app.extraction.trust import delivery_days, parse_count
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Currency, Platform, ProductListing, Review, ReviewSet

HOME_URL = "https://shop.tiktok.com/my"
SEARCH_URL = "https://shop.tiktok.com/my/s?q={query}"
CHECK_MESSAGE = "TikTok Shop is asking for a login or a verification check in Pricee's Chrome window."
SEARCH_COMPONENT = "feed_list_search_word"

READ_STATE_JS = """() => {
  const el = document.getElementById('__MODERN_ROUTER_DATA__');
  return el ? el.textContent : null;
}"""
# A real check is a visible captcha panel (every page ships TikTok's captcha loader script, so the page source
# always mentions "captcha" and can't be used to decide).
CHECK_VISIBLE_JS = """() => !!document.querySelector(
  '#captcha-verify-container-main-page, .captcha-verify-container, #captcha_container, .secsdk-captcha-drag-icon')"""


def product_url(product_id: str) -> str:
    return f"https://shop.tiktok.com/my/pdp/{product_id}"


def _money(value: Any) -> Decimal | None:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return amount.quantize(CENT) if amount > 0 else None


NEW_CUSTOMER_DISCOUNT = Decimal("0.9")


def _discount(info: dict[str, Any]) -> Decimal:
    try:
        return Decimal(str(info.get("discount_decimal") or 0))
    except (InvalidOperation, ValueError):
        return Decimal(0)


def _components(state: dict[str, Any]) -> list[dict[str, Any]]:
    components: list[dict[str, Any]] = []
    for page in (state.get("loaderData") or {}).values():
        if isinstance(page, dict):
            components += [c for c in (page.get("page_config") or {}).get("components_map") or []
                           if isinstance(c, dict)]
    return components


def _component(state: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((c.get("component_data") or {} for c in _components(state) if c.get("component_name") == name),
                None)


def _image(image: dict[str, Any] | None) -> str | None:
    urls = (image or {}).get("url_list") or []
    return urls[0] if urls else None


def parse_search(state: dict[str, Any], limit: int) -> list[ProductListing]:
    data = _component(state, SEARCH_COMPONENT)
    if data is None:
        raise AdapterError("TikTok Shop didn't return search results.")
    listings: list[ProductListing] = []
    for item in data.get("products") or []:
        info = item.get("product_price_info") or {}
        if info.get("currency_name", "MYR") != "MYR" or not item.get("product_id") or not item.get("title"):
            continue
        price = _money(info.get("sale_price_decimal"))
        if price is None or _discount(info) >= NEW_CUSTOMER_DISCOUNT:
            price = _money(info.get("single_product_price_decimal")) or price
        if price is None:
            continue
        original = _money(info.get("origin_price_decimal"))
        rate = item.get("rate_info") or {}
        title = item["title"]
        fastest, slowest = delivery_days(Platform.TIKTOK, True)
        listings.append(ProductListing(
            platform=Platform.TIKTOK,
            product_id=str(item["product_id"]),
            title=title,
            product_url=((item.get("seo_url") or {}).get("canonical_url") or product_url(item["product_id"])),
            price=price,
            currency=Currency.MYR,
            original_price=original if original and original > price else None,
            image_url=_image(item.get("image")),
            brand_model=((item.get("brand_info") or {}).get("brand_name") or None),
            category=infer_category(title),
            seller=(item.get("seller_info") or {}).get("shop_name"),
            rating=float(rate["score"]) if rate.get("score") else None,
            rating_count=parse_count(rate.get("review_count")) or None,
            sold_count=(item.get("sold_info") or {}).get("sold_count") or None,
            ships_from="Malaysia",
            ships_locally=True,
            delivery_min_days=fastest,
            delivery_max_days=slowest,
        ))
        if len(listings) >= limit:
            break
    return listings


def _sku_price(product: dict[str, Any]) -> tuple[Decimal | None, Decimal | None, bool]:
    """(sale, original, has_variants) of the default SKU, or the cheapest SKU in stock."""
    skus = [s for s in product.get("skus") or [] if isinstance(s, dict)]
    default = next((s for s in skus if s.get("sku_id") == product.get("default_sku_id")), None)
    in_stock = [s for s in skus if (s.get("stock") or 0) > 0] or skus
    chosen = default or min(in_stock, key=lambda s: _money((s.get("price") or {}).get("sale_price_decimal"))
                            or Decimal("Infinity"), default=None)
    prices = {(_money((s.get("price") or {}).get("sale_price_decimal"))) for s in skus}
    price = (chosen or {}).get("price") or product.get("price") or {}
    return (_money(price.get("sale_price_decimal")), _money(price.get("origin_price_decimal")), len(prices) > 1)


def parse_product(state: dict[str, Any]) -> ProductListing:
    data = _component(state, "product_info")
    product = (data or {}).get("product_info") or {}
    if not product.get("product_id") or not product.get("title"):
        raise AdapterError("Couldn't read this TikTok Shop product.")
    sale, original, variants = _sku_price(product)
    if sale is None:
        raise AdapterError("This TikTok Shop product has no price right now.")
    logistic = product.get("logistic") or {}
    fee = (logistic.get("shipping_fee") or {})
    shipping = Decimal(0) if logistic.get("free_shipping") else _money(fee.get("price_val"))
    review = product.get("review") or {}
    shop = (data or {}).get("shop_info") or {}
    specs = {s.get("name"): s.get("value") for s in product.get("specifications") or []
             if isinstance(s, dict) and s.get("name") and s.get("value")}
    categories = [c.get("category_name", "") for c in (data or {}).get("categories") or []]
    title = product["title"]
    local = True
    fastest, slowest = logistic.get("delivery_min_days"), logistic.get("delivery_max_days")
    if not fastest or not slowest:
        fastest, slowest = delivery_days(Platform.TIKTOK, local)
    return ProductListing(
        platform=Platform.TIKTOK,
        product_id=str(product["product_id"]),
        title=title,
        product_url=product_url(product["product_id"]),
        price=sale,
        currency=Currency.MYR,
        original_price=original if original and original > sale else None,
        shipping_fee=shipping,
        image_url=_image((product.get("images") or [None])[0]),
        brand_model=specs.get("Brand") or specs.get("Jenama"),
        specifications=dict(list(specs.items())[:10]),
        category=infer_category(title, *categories),
        seller=shop.get("shop_name"),
        has_variants=variants,
        rating=float(review["product_rating"]) if review.get("product_rating") else None,
        rating_count=parse_count(review.get("review_count")) or None,
        sold_count=parse_count(product.get("sold_count")) or None,
        ships_from="Malaysia",
        ships_locally=local,
        delivery_min_days=fastest,
        delivery_max_days=slowest,
    )


def parse_reviews(state: dict[str, Any]) -> ReviewSet:
    """The product page carries the rating, the review count and the first page of reviews."""
    data = _component(state, "product_info") or {}
    product = data.get("product_info") or {}
    info = data.get("review_info") or {}
    review = product.get("review") or {}
    reviews = [
        Review(rating=int(r["review_rating"]), text=r["review_text"].strip(), variant=r.get("sku_specification"),
               verified=bool(r.get("is_verified_purchase")))
        for r in info.get("product_reviews") or []
        if r.get("review_text") and str(r.get("review_rating", "")).isdigit()
    ]
    return ReviewSet(
        platform=Platform.TIKTOK,
        product_id=str(product.get("product_id") or ""),
        rating=float(review["product_rating"]) if review.get("product_rating") else None,
        count=parse_count(info.get("total_reviews") or review.get("review_count")) or 0,
        distribution={},
        reviews=reviews[:20],
    )


class TikTokAdapter(PlatformAdapter):
    platform = Platform.TIKTOK

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def _state(self, url: str) -> dict[str, Any]:
        async with self._browser.page("tiktok") as page:
            await page.goto(url, wait_until="domcontentloaded", referer=HOME_URL)
            raw = await self._read_state(page)
            if not raw:  # a slow first load: one reload, as a shopper would
                await page.reload(wait_until="domcontentloaded")
                raw = await self._read_state(page)
            if not raw:
                raise AdapterError("TikTok Shop didn't load this page in time.")
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise AdapterError("TikTok Shop returned a page Pricee couldn't read.") from exc

    async def _read_state(self, page: Page) -> str | None:
        for _ in range(24):
            await self._raise_if_check(page)
            try:
                raw = await evaluate_in_page(page, READ_STATE_JS)
            except Exception:  # the page was still navigating (TikTok rewrites /pdp/<id> to /pdp/<slug>/<id>)
                raw = None
            if raw:
                return raw
            await page.wait_for_timeout(500)
        return None

    @staticmethod
    async def _raise_if_check(page: Page) -> None:
        if "tiktok.com/login" in page.url or "/verify" in page.url:
            raise AdapterError(CHECK_MESSAGE, kind="check")
        if await evaluate_in_page(page, CHECK_VISIBLE_JS):
            raise AdapterError(CHECK_MESSAGE, kind="check")

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        return parse_search(await self._state(SEARCH_URL.format(query=quote_plus(query.text))), query.limit)

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        return parse_product(await self._state(source.url or source.canonical_url))

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        return parse_reviews(await self._state(product_url(listing.product_id)))

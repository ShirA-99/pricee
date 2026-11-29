"""Reviews for review insights, read the way a shopper reads them: open the product page, scroll to the reviews,
and take the page's own review call (Shopee `get_ratings`, Lazada and AliExpress `mtop … review` lists).

Each parser returns a ReviewSet: rating, review count, the 5 → 1 star distribution when the marketplace shows it,
and up to 20 recent review texts.
"""

import asyncio
import json
import re
from collections.abc import Callable
from typing import Any

from app.adapters.base import AdapterError
from app.adapters.browser import BrowserPool, listening
from app.schemas import Platform, ProductListing, Review, ReviewSet

MAX_REVIEWS = 20
_JSONP = re.compile(r"^[\w.$]+\((.*)\)\s*;?\s*$", re.S)


def load_json(text: str) -> Any:
    """JSON, or the JSON inside a JSONP callback (the mtop gateways answer with `mtopjsonp1({...})`)."""
    text = text.strip()
    match = _JSONP.match(text)
    return json.loads(match.group(1) if match else text)


async def capture_reviews(browser: BrowserPool, key: str, url: str, needle: str,
                          has_reviews: Callable[[Any], bool], timeout: float = 18) -> Any:
    """Open the product page, scroll like a shopper until a review call with reviews in it arrives, and return its
    JSON. Pages also make review calls that carry only the summary (or nothing): the last of those is returned if
    no call with reviews comes in time (a product with no reviews yet)."""
    found: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
    seen: list[Any] = []

    async def on_response(response) -> None:
        if needle not in response.url or found.done():
            return
        try:
            data = load_json(await response.text())
        except Exception:  # discarded or non-JSON body: wait for the next one
            return
        seen.append(data)
        if has_reviews(data) and not found.done():
            found.set_result(data)

    async with browser.page(key) as page, listening(page, "response", on_response):
        await page.goto(url, wait_until="domcontentloaded")
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while not found.done() and loop.time() < deadline:
            await page.mouse.wheel(0, 900)
            await asyncio.sleep(1.0)
        if found.done():
            return found.result()
        if seen:
            return seen[-1]
        raise AdapterError("The reviews didn't load in time.")


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def shopee_has_reviews(data: Any) -> bool:
    return bool(((data or {}).get("data") or {}).get("ratings"))


def lazada_has_reviews(data: Any) -> bool:
    return bool((((data or {}).get("data") or {}).get("module") or {}).get("reviews"))


def aliexpress_has_reviews(data: Any) -> bool:
    return bool(((data or {}).get("data") or {}).get("evaViewList"))


def parse_shopee_reviews(data: dict[str, Any], listing: ProductListing) -> ReviewSet:
    body = data.get("data") or {}
    summary = body.get("item_rating_summary") or {}
    counts = summary.get("rating_count") or []  # [1★, 2★, 3★, 4★, 5★]
    distribution = {star: int(counts[star - 1]) for star in range(5, 0, -1) if len(counts) >= star}
    total = summary.get("rating_total") or sum(distribution.values()) or listing.rating_count or 0
    rating = (sum(s * n for s, n in distribution.items()) / sum(distribution.values())
              if sum(distribution.values()) else listing.rating)
    reviews = [Review(rating=int(r["rating_star"]), text=_clean(r.get("comment")),
                      variant=((r.get("product_items") or [{}])[0] or {}).get("model_name"))
               for r in body.get("ratings") or [] if _clean(r.get("comment")) and r.get("rating_star")]
    return ReviewSet(platform=Platform.SHOPEE, product_id=listing.product_id,
                     rating=round(rating, 2) if rating else None, count=int(total), distribution=distribution,
                     reviews=reviews[:MAX_REVIEWS])


def parse_lazada_reviews(data: dict[str, Any], listing: ProductListing) -> ReviewSet:
    module = (data.get("data") or {}).get("module") or {}
    reviews = []
    for r in module.get("reviews") or []:
        text = " ".join(_clean(c.get("content")) for c in r.get("reviewContentList") or [] if c.get("content"))
        if text and r.get("rating"):
            reviews.append(Review(rating=int(r["rating"]), text=text, variant=r.get("skuInfo") or None))
    return ReviewSet(platform=Platform.LAZADA, product_id=listing.product_id, rating=listing.rating,
                     count=listing.rating_count or len(reviews), reviews=reviews[:MAX_REVIEWS])


def parse_aliexpress_reviews(data: dict[str, Any], listing: ProductListing) -> ReviewSet:
    body = data.get("data") or {}
    stats = body.get("productEvaluationStatistic") or {}
    names = {5: "fiveStarNum", 4: "fourStarNum", 3: "threeStarNum", 2: "twoStarNum", 1: "oneStarNum"}
    distribution = {star: int(stats[key]) for star, key in names.items() if key in stats}
    reviews = []
    for r in body.get("evaViewList") or []:
        text = _clean(r.get("buyerTranslationFeedback") or r.get("buyerFeedback"))  # English where translated
        if text and r.get("buyerEval") is not None:
            stars = max(1, min(5, round(int(r["buyerEval"]) / 20)))  # buyerEval is 0-100
            reviews.append(Review(rating=stars, text=text, variant=r.get("skuInfo") or None))
    return ReviewSet(platform=Platform.ALIEXPRESS, product_id=listing.product_id,
                     rating=stats.get("evarageStar") or listing.rating,
                     count=int(stats.get("totalNum") or body.get("totalNum") or listing.rating_count or 0),
                     distribution=distribution, reviews=reviews[:MAX_REVIEWS])


def from_listing(listing: ProductListing, missing_texts: str = "not_offered") -> ReviewSet:
    """What the search result already says (rating and count): for marketplaces without a review reader, or when
    the review page couldn't be read (`missing_texts="not_read"`)."""
    return ReviewSet(platform=listing.platform, product_id=listing.product_id, rating=listing.rating,
                     count=listing.rating_count or 0, missing_texts=missing_texts)

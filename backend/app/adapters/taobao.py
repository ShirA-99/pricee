"""Taobao connector. Needs a logged-in session (attached Chrome, scripts/start_chrome.py).

The search page loads results through Taobao's mtop JSONP call; the response holding `itemsArray` is
captured. Prices are in CNY; shipping to Malaysia is always estimated (forwarder rules).
"""

import asyncio
import json
import re
from typing import Any
from urllib.parse import quote

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery, looks_like_check
from app.adapters.browser import BrowserPool, listening
from app.extraction.normalizer import infer_category, parse_money
from app.extraction.trust import delivery_days, parse_count
from app.schemas import Currency, Platform, ProductListing

SEARCH_URL = "https://s.taobao.com/search?q={query}"
SEARCH_API = "mtop.relationrecommend.wirelessrecommend.recommend"
SESSION_MESSAGE = "Taobao is asking for a login or a verification check in Pricee's Chrome window."
_TAGS = re.compile(r"<[^>]+>")
TAOBAO_DAYS = delivery_days(Platform.TAOBAO, local=False)  # via a forwarder in China


def parse_jsonp(body: str) -> dict[str, Any]:
    start, end = body.find("("), body.rfind(")")
    return json.loads(body[start + 1:end] if start != -1 and end > start and not body.lstrip().startswith("{")
                      else body)


def is_blocked(payload: dict[str, Any]) -> bool:
    return any(code.startswith(("FAIL_SYS_SESSION_EXPIRED", "FAIL_SYS_USER_VALIDATE", "FAIL_SYS_TOKEN"))
               for code in payload.get("ret") or [])


def wants_a_person(payload: dict[str, Any]) -> bool:
    """Verification or expired login; unlike FAIL_SYS_TOKEN (the page retries that by itself)."""
    return any(code.startswith(("FAIL_SYS_SESSION_EXPIRED", "FAIL_SYS_USER_VALIDATE"))
               for code in payload.get("ret") or [])


def parse_search(payload: dict[str, Any], limit: int) -> list[ProductListing]:
    listings: list[ProductListing] = []
    for item in (payload.get("data") or {}).get("itemsArray") or []:
        item_id = item.get("item_id")
        price = parse_money(item.get("price") or (item.get("priceShow") or {}).get("price"))
        title = _TAGS.sub("", item.get("title") or "").strip()
        if not item_id or price is None or not title:
            continue
        image = item.get("pic_path")
        listings.append(ProductListing(
            platform=Platform.TAOBAO,
            product_id=str(item_id),
            title=title,
            product_url=f"https://item.taobao.com/item.htm?id={item_id}",
            price=price,
            currency=Currency.CNY,
            image_url="https:" + image if image and image.startswith("//") else image,
            category=infer_category(title),
            seller=item.get("nick"),
            sold_count=parse_count(item.get("realSales")),
            official_store="Tmall" if any(icon.get("alias") in ("tmall", "tmallPC")
                                          for icon in item.get("icons") or []) else None,
            ships_from="China",
            ships_locally=False,
            delivery_min_days=TAOBAO_DAYS[0],
            delivery_max_days=TAOBAO_DAYS[1],
        ))
        if len(listings) >= limit:
            break
    return listings


class TaobaoAdapter(PlatformAdapter):
    platform = Platform.TAOBAO

    def __init__(self, browser: BrowserPool) -> None:
        self._browser = browser

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        found: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        blocked = asyncio.Event()  # the search API answered with a session/verification error

        async def on_response(response) -> None:
            if SEARCH_API not in response.url or found.done():
                return
            try:
                payload = parse_jsonp(await response.text())
            except Exception:  # punish pages and other non-JSON bodies
                return
            if wants_a_person(payload):
                blocked.set()
            # Early calls can fail with a transient token error before the page retries, so only the
            # response that carries results resolves the search; otherwise it times out below.
            if (payload.get("data") or {}).get("itemsArray") is not None and not found.done():
                found.set_result(payload)

        async with self._browser.page("taobao") as page, listening(page, "response", on_response):
            await page.goto(SEARCH_URL.format(query=quote(query.text)), wait_until="domcontentloaded")
            try:
                payload = await asyncio.wait_for(found, timeout=15)
            except TimeoutError as exc:
                if blocked.is_set() or looks_like_check(page.url, await _content(page)):
                    raise AdapterError(SESSION_MESSAGE, kind="check") from exc
                raise AdapterError("Taobao search didn't load in time.") from exc
        return parse_search(payload, query.limit)


async def _content(page) -> str:  # noqa: ANN001
    try:
        return await page.content()
    except Exception:
        return ""

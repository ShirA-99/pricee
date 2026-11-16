"""Save one raw search response per marketplace, to see which fields they carry (for new connector fields).

    .venv/Scripts/python.exe scripts/capture_raw.py OUT_DIR ["search words"]

Uses the attached Pricee Chrome (PRICEE_BROWSER_CDP_URL, default http://127.0.0.1:9222), one marketplace at
a time with a pause in between. Writes shopee.json, lazada.json, aliexpress.json and taobao.json.
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote, quote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.aliexpress import READ_ITEMS_JS, search_slug  # noqa: E402
from app.adapters.aliexpress import SEARCH_URL as ALI_URL  # noqa: E402
from app.adapters.browser import BrowserPool, listening  # noqa: E402
from app.adapters.driver import evaluate_in_page
from app.adapters.lazada import SEARCH_URL as LAZADA_URL  # noqa: E402
from app.adapters.shopee import SEARCH_URL as SHOPEE_URL  # noqa: E402
from app.adapters.taobao import SEARCH_API, parse_jsonp  # noqa: E402
from app.adapters.taobao import SEARCH_URL as TAOBAO_URL  # noqa: E402


async def capture_json(pool: BrowserPool, key: str, url: str, needle: str, text: bool = False):
    found = asyncio.get_running_loop().create_future()

    async def on_response(response) -> None:
        if needle not in response.url or found.done():
            return
        try:
            body = parse_jsonp(await response.text()) if text else await response.json()
        except Exception:
            return
        if text and (body.get("data") or {}).get("itemsArray") is None:
            return
        if not found.done():
            found.set_result(body)

    async with pool.page(key) as page, listening(page, "response", on_response):
        await page.goto(url, wait_until="domcontentloaded")
        return await asyncio.wait_for(found, timeout=20)


async def main() -> None:
    out = Path(sys.argv[1])
    words = sys.argv[2] if len(sys.argv) > 2 else "anker power bank"
    out.mkdir(parents=True, exist_ok=True)
    pool = BrowserPool(Path(".data/unused"), cdp_url=os.environ.get("PRICEE_BROWSER_CDP_URL", "http://127.0.0.1:9222"))
    try:
        jobs = [
            ("shopee", lambda: capture_json(pool, "shopee", SHOPEE_URL.format(query=quote(words)),
                                            "/api/v4/search/search_items")),
            ("lazada", lambda: capture_json(pool, "lazada", LAZADA_URL.format(query=quote_plus(words)), "ajax=true")),
            ("taobao", lambda: capture_json(pool, "taobao", TAOBAO_URL.format(query=quote(words)), SEARCH_API,
                                            text=True)),
        ]
        for name, job in jobs:
            try:
                data = await job()
                (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
                print("saved", name)
            except Exception as exc:  # noqa: BLE001
                print(name, "failed:", type(exc).__name__, exc)
            await asyncio.sleep(4)
        async with pool.page("aliexpress") as page:
            await page.goto(ALI_URL.format(query=search_slug(words)), wait_until="domcontentloaded")
            items = None
            for _ in range(30):
                items = await evaluate_in_page(page, READ_ITEMS_JS)
                if items:
                    break
                await asyncio.sleep(0.5)
        (out / "aliexpress.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        print("saved aliexpress")
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())

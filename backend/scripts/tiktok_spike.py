"""Investigate what shop.tiktok.com offers a Malaysian visitor: home, search routes, product pages, JSON calls.

    .venv/Scripts/python.exe scripts/tiktok_spike.py OUT_DIR ["search words"]

Uses the attached Pricee Chrome (PRICEE_BROWSER_CDP_URL, default http://127.0.0.1:9222), one page at a time
with pauses. Never solves checks. Writes summary.json, responses.json, one screenshot and text dump per step.
"""

import asyncio
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote, quote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.base import looks_like_check  # noqa: E402
from app.adapters.browser import BrowserPool, listening  # noqa: E402

PAUSE = 7


async def visit(pool: BrowserPool, out: Path, name: str, url: str, responses: list[dict]) -> dict:
    seen: list[dict] = []

    async def on_response(response) -> None:
        ctype = response.headers.get("content-type", "")
        if "json" not in ctype and "javascript" not in ctype:
            return
        if "tiktok" not in response.url and "ttwstatic" not in response.url and "ibytedtos" not in response.url:
            return
        entry = {"step": name, "url": response.url[:300], "status": response.status, "type": ctype[:40]}
        if "json" in ctype:
            try:
                body = await response.json()
                entry["keys"] = list(body)[:20] if isinstance(body, dict) else type(body).__name__
                text = json.dumps(body, ensure_ascii=False)
                entry["size"] = len(text)
                entry["has_product"] = any(k in text for k in ('"product_id"', '"productId"', '"product_name"'))
                if entry["has_product"] or entry["size"] > 5000:
                    fn = out / f"{name}_json_{len(seen)}.json"
                    fn.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
                    entry["saved"] = fn.name
            except Exception as exc:  # noqa: BLE001
                entry["error"] = type(exc).__name__
        seen.append(entry)

    async with pool.page("tiktok-spike", block_resources=False) as page, listening(page, "response", on_response):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except Exception as exc:  # noqa: BLE001
            print(name, "goto failed:", exc)
        await asyncio.sleep(6)
        final = page.url
        title = await page.title()
        body = await page.inner_text("body") if await page.query_selector("body") else ""
        html = await page.content()
        links = sorted(set(re.findall(r'href="([^"]*(?:/view/product/|/pdp/|/product/)[^"]*)"', html)))[:20]
        scripts = re.findall(r'<script[^>]*id="([^"]+)"[^>]*>', html)
        await page.screenshot(path=out / f"{name}.png")
        (out / f"{name}.txt").write_text(body[:6000], encoding="utf-8")
        (out / f"{name}.html").write_text(html, encoding="utf-8")
    responses.extend(seen)
    result = {"step": name, "requested": url, "final_url": final, "title": title,
              "looks_like_check": looks_like_check(final, html[:20000]) or "captcha" in html.lower()[:200000],
              "body_chars": len(body), "product_links": links, "script_ids": scripts[:30],
              "json_responses": len(seen)}
    print(json.dumps(result, ensure_ascii=False)[:600], flush=True)
    return result


async def search_ui(pool: BrowserPool, out: Path, words: str) -> dict:
    """Use the storefront's own search box (shop.tiktok.com/my) and record where it goes and what it calls."""
    calls: list[dict] = []

    async def on_response(response) -> None:
        if "/api/" not in response.url or "tiktok" not in response.url:
            return
        try:
            body = await response.json()
        except Exception:  # noqa: BLE001
            return
        text = json.dumps(body, ensure_ascii=False)
        entry = {"url": response.url[:400], "method": response.request.method, "size": len(text),
                 "post": (response.request.post_data or "")[:600]}
        if "product" in text and len(text) > 3000:
            fn = out / f"search_api_{len(calls)}.json"
            fn.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
            entry["saved"] = fn.name
        calls.append(entry)

    async with pool.page("tiktok-spike2", block_resources=False) as page, listening(page, "response", on_response):
        await page.goto("https://shop.tiktok.com/my", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(5)
        box = page.locator("input[type='search'], input[placeholder*='earch' i], input[type='text']").first
        await box.click()
        await box.fill(words)
        await box.press("Enter")
        await asyncio.sleep(9)
        html = await page.content()
        result = {"final_url": page.url, "title": await page.title(),
                  "product_links": sorted(set(re.findall(r'href="([^"]*/pdp/[^"]*)"', html)))[:15],
                  "api_calls": calls}
        await page.screenshot(path=out / "search_ui.png")
        (out / "search_ui.txt").write_text((await page.inner_text("body"))[:8000], encoding="utf-8")
        (out / "search_ui.html").write_text(html, encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "api_calls"}, ensure_ascii=False)[:1500], flush=True)
    for c in calls:
        print("  API", c["method"], c["url"][:200], c["size"], c.get("saved", ""), flush=True)
    return result


async def product_page(pool: BrowserPool, out: Path, url: str) -> dict:
    """Read a product page's server-rendered state (__MODERN_ROUTER_DATA__ / __MODERN_SSR_DATA__)."""
    async with pool.page("tiktok-spike3", block_resources=False) as page:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(6)
        found = {}
        for sid in ("__MODERN_ROUTER_DATA__", "__MODERN_SSR_DATA__"):
            raw = await page.evaluate(f"() => document.getElementById('{sid}')?.textContent || ''")
            if raw:
                (out / f"product_{sid.strip('_').lower()}.json").write_text(raw, encoding="utf-8")
                found[sid] = len(raw)
        await page.screenshot(path=out / "product.png")
        (out / "product.txt").write_text((await page.inner_text("body"))[:8000], encoding="utf-8")
        result = {"url": page.url, "title": await page.title(), "state_scripts": found}
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


async def main() -> None:
    out = Path(sys.argv[1])
    words = sys.argv[2] if len(sys.argv) > 2 else "anker power bank"
    out.mkdir(parents=True, exist_ok=True)
    pool = BrowserPool(Path(".data/unused"), cdp_url=os.environ.get("PRICEE_BROWSER_CDP_URL", "http://127.0.0.1:9222"))
    responses: list[dict] = []
    steps: list[dict] = []
    if "--search" in sys.argv:
        try:
            result = await search_ui(pool, out, words)
            await asyncio.sleep(PAUSE)
            link = next(iter(result["product_links"]), None)
            if link:
                await product_page(pool, out, link if link.startswith("http") else "https://shop.tiktok.com" + link)
        finally:
            await pool.close()
        return
    try:
        candidates = [
            ("home", "https://shop.tiktok.com/?region=MY"),
            ("search_q", f"https://shop.tiktok.com/search?q={quote(words)}&region=MY"),
            ("search_view", f"https://shop.tiktok.com/view/search?keyword={quote(words)}&region=MY"),
            ("www_shop", f"https://www.tiktok.com/shop/s/{quote_plus(words).replace('+', '-')}"),
        ]
        for name, url in candidates:
            steps.append(await visit(pool, out, name, url, responses))
            await asyncio.sleep(PAUSE)
        product = next((link for s in steps for link in s["product_links"]), None)
        if product:
            if product.startswith("/"):
                product = "https://shop.tiktok.com" + product
            steps.append(await visit(pool, out, "product", product, responses))
    finally:
        (out / "summary.json").write_text(json.dumps(steps, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "responses.json").write_text(json.dumps(responses, ensure_ascii=False, indent=1), encoding="utf-8")
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())

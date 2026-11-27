"""Black-box system checks against the running backend (final report, Chapter 6 test design specifications).

Records the actual response for each negative/edge case and a few UI behaviours, in assets/live/system_checks.json.
Uses only cached searches, so it sends no new marketplace requests.

    ..\\..\\backend\\.venv\\Scripts\\python.exe system_checks.py
"""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

HERE = Path(__file__).parent
OUT = HERE / "assets" / "live" / "system_checks.json"
API = "http://127.0.0.1:8000/api"
URL = "http://127.0.0.1:8000"
QUERY = "anker power bank 10000mah"
LIGHT = "localStorage.setItem('pricee.theme.v1', 'light'); localStorage.setItem('pricee.lang.v1', 'en')"


def api_checks() -> list[dict]:
    results = []
    with httpx.Client(timeout=30) as c:
        def record(case: str, response: httpx.Response) -> None:
            body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            results.append({"case": case, "status": response.status_code, "detail": body.get("detail")})

        record("link from an unsupported site", c.post(f"{API}/compare/link", json={"url": "https://www.amazon.com/dp/B0C1234"}))
        record("Shopee link that is not a product page", c.post(f"{API}/compare/link", json={"url": "https://shopee.com.my/mall"}))
        record("TikTok Shop link that is not a product page",
               c.post(f"{API}/compare/link", json={"url": "https://shop.tiktok.com/my"}))
        record("empty link", c.post(f"{API}/compare/link", json={"url": "   "}))
        record("image over 5 MB", c.post(f"{API}/compare/image",
                                         files={"file": ("big.jpg", b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10), "image/jpeg")}))
        record("text file sent as an image", c.post(f"{API}/compare/image",
                                                    files={"file": ("notes.png", b"hello, not an image", "image/png")}))
        record("name too short", c.post(f"{API}/compare/text", json={"query": "a"}))
        record("unknown or expired job", c.get(f"{API}/compare/0123456789abcdef"))
        job = c.post(f"{API}/compare/text", json={"query": QUERY}, headers={"Accept-Language": "ms-MY,ms;q=0.9"}).json()
        results.append({"case": "Accept-Language ms", "status": 202,
                        "detail": c.get(f"{API}/compare/{job['job_id']}").json().get("language")})
        health = c.get(f"{API}/health").json()
        results.append({"case": "health", "status": 200,
                        "detail": {p: v["connected"] for p, v in health["platforms"].items()},
                        "photo_identifier": health["photo_identifier"]})
    return results


async def ui_checks() -> list[dict]:
    results = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        # NFR-02: no horizontal scrolling at 360 px on the home and results pages
        ctx = await browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True)
        await ctx.add_init_script(LIGHT)
        page = await ctx.new_page()
        await page.goto(URL, wait_until="networkidle")
        await page.wait_for_timeout(2000)
        home_w = await page.evaluate("document.documentElement.scrollWidth")
        box = page.get_by_label("Product name or link").filter(visible=True)
        await box.fill(QUERY)
        await box.press("Enter")
        await page.wait_for_url("**/results/**")
        await page.wait_for_function("document.body.innerText.includes('Compared')", timeout=60000)
        await page.wait_for_timeout(1500)
        results_w = await page.evaluate("document.documentElement.scrollWidth")
        results.append({"case": "360 px layout", "home_scroll_width": home_w, "results_scroll_width": results_w,
                        "pass": home_w <= 360 and results_w <= 360})
        await ctx.close()

        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(LIGHT)
        page = await ctx.new_page()
        await page.goto(URL, wait_until="networkidle")
        box = page.get_by_label("Product name or link").filter(visible=True)
        await box.fill(QUERY)
        await box.press("Enter")
        await page.wait_for_url("**/results/**")
        await page.wait_for_function("document.body.innerText.includes('Compared')", timeout=60000)
        await page.wait_for_timeout(2500)

        async def ranking() -> list[str]:
            labels = await page.eval_on_selector_all(
                '[aria-label^="Rank "]', "els => els.filter(e => e.offsetParent !== null).map(e => e.getAttribute('aria-label'))")
            return [x for x in labels if "true total" in x][:4]

        await page.get_by_role("button", name="Table view").filter(visible=True).first.click()
        await page.wait_for_timeout(1000)
        before = await ranking()
        # FR-13: the Buy button of the best deal opens the listing's own URL in a new tab
        async with page.expect_popup() as popup:
            await page.get_by_role("button", name="Buy on").filter(visible=True).first.click()
        opened = (await popup.value).url
        await (await popup.value).close()
        results.append({"case": "Buy opens the listing", "opened_url": opened})

        # My vouchers: RM60 on Lazada is applied before SST and the ranking updates on the device
        await page.get_by_text("My vouchers").filter(visible=True).first.click()
        await page.wait_for_timeout(600)
        field = page.get_by_label("Your voucher amount for Lazada").filter(visible=True)
        await field.fill("60")
        await field.press("Tab")
        await page.wait_for_timeout(1500)
        after = await ranking()
        results.append({"case": "own voucher re-ranks", "voucher": "Lazada RM60", "before": before, "after": after})
        await field.fill("")
        await field.press("Tab")
        await ctx.close()

        # Languages: switching in Settings re-renders the page in place, and Malay (the longest strings) still fits
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(LIGHT)
        page = await ctx.new_page()
        await page.goto(URL + "/settings", wait_until="networkidle")
        await page.get_by_role("radio", name="中文").click()
        await page.wait_for_timeout(600)
        body = await page.inner_text("body")
        results.append({"case": "language switch without reload", "shows": ["设置" in body, "购物篮" in body],
                        "url": page.url, "pass": "设置" in body and "购物篮" in body})
        await ctx.close()
        ctx = await browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True)
        await ctx.add_init_script(LIGHT + "; localStorage.setItem('pricee.lang.v1', 'ms')")
        page = await ctx.new_page()
        widths = {}
        for path in ("/", "/basket", "/settings", "/about"):
            await page.goto(URL + path, wait_until="networkidle")
            await page.wait_for_timeout(1200)
            widths[path] = await page.evaluate("document.documentElement.scrollWidth")
        results.append({"case": "360 px layout in Bahasa Melayu", "scroll_widths": widths,
                        "pass": all(w <= 360 for w in widths.values())})
        await ctx.close()
        await browser.close()
    return results


def main() -> None:
    record = {"run_at": datetime.now(UTC).isoformat(), "api": api_checks(), "ui": asyncio.run(ui_checks())}
    OUT.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

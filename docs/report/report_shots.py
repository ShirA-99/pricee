"""Light-mode screenshots of every interface for the final report (Chapter 4 and the user manual).

Needs the backend on :8000 (attached to the Pricee Chrome) serving the current web export. Uses queries that
the live session (live_session.py) has just cached, so it sends almost no new marketplace requests.

    ..\\..\\backend\\.venv\\Scripts\\python.exe report_shots.py [extras | features]
"""

import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import Page, async_playwright

HERE = Path(__file__).parent
OUT = HERE / "assets" / "screens"
URL = "http://127.0.0.1:8000"
QUERY = "anker power bank 10000mah"
PHOTO = HERE.parent / "poster" / "assets" / "sample-photo.jpg"
LINK = "https://shopee.com.my/product/123456/7890123456"
LIGHT = "localStorage.setItem('pricee.theme.v1', 'light'); localStorage.setItem('pricee.lang.v1', 'en')"
SECOND = "baseus 65w gan charger"  # second basket item (also cached by the live session)
LIVE = HERE / "assets" / "live"


async def wait_done(page: Page, timeout: float = 90) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < timeout:
        if "Compared" in await page.inner_text("body"):
            return time.perf_counter() - start
        await page.wait_for_timeout(500)
    raise RuntimeError("comparison did not finish")


async def scroll_to(page: Page, text: str, offset: int = 120, last: bool = False) -> None:
    """Scroll so the first (or last) visible element starting with `text` sits `offset` px down. Uses the app's
    own scroll view when there is one, else the window."""
    await page.evaluate("""([text, offset, last]) => {
        const visible = d => d.offsetParent !== null;
        const all = [...document.querySelectorAll('div')].filter(d => visible(d) && d.textContent.trim().startsWith(text));
        const el = last ? all[all.length - 1] : all[0];
        if (!el) return;
        let s = el;
        while (s && !(s.scrollHeight > s.clientHeight + 10 && getComputedStyle(s).overflowY !== 'visible')) s = s.parentElement;
        if (s) s.scrollTop += el.getBoundingClientRect().top - offset;
        else window.scrollBy(0, el.getBoundingClientRect().top - offset);
    }""", [text, offset, last])
    await page.wait_for_timeout(1200)


async def scroll_top(page: Page) -> None:
    await page.evaluate("""() => document.querySelectorAll('div').forEach(d => {
        if (d.scrollHeight > d.clientHeight + 10 && getComputedStyle(d).overflowY !== 'visible') d.scrollTop = 0; })""")
    await page.wait_for_timeout(600)


async def shot(page: Page, name: str, **kwargs) -> None:
    await page.screenshot(path=OUT / f"{name}.png", **kwargs)
    print("shot", name, flush=True)


async def name_search(page: Page, query: str) -> float:
    await page.goto(URL, wait_until="networkidle")
    box = page.get_by_label("Product name or link").filter(visible=True)
    await box.fill(query)
    await box.press("Enter")
    await page.wait_for_url("**/results/**", timeout=30000)
    took = await wait_done(page)
    await page.wait_for_timeout(3000)
    return took


async def desktop(browser) -> None:
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                                    color_scheme="light")
    await ctx.add_init_script(LIGHT)
    page = await ctx.new_page()

    await page.goto(URL, wait_until="networkidle")
    await page.wait_for_timeout(3000)
    await shot(page, "home_desktop")
    await scroll_to(page, "Shop by category", 110)
    await shot(page, "home_sections")
    await scroll_to(page, "How it works", 90, last=True)
    await shot(page, "home_how")

    await scroll_top(page)
    box = page.get_by_label("Product name or link").filter(visible=True)
    await box.fill(LINK)
    await page.wait_for_timeout(500)
    await shot(page, "searchbar", clip={"x": 0, "y": 0, "width": 1440, "height": 180})
    await box.fill("")

    print(f"results in {await name_search(page, QUERY):.1f}s", flush=True)
    await shot(page, "results_top")
    watch = page.get_by_role("button", name="Watch price").filter(visible=True)
    if await watch.count():
        await watch.first.click()
        await page.wait_for_timeout(500)
    why = page.get_by_role("button", name="Why this match").filter(visible=True)
    if await why.count() > 1:
        await why.nth(1).click()
        await page.wait_for_timeout(600)
    await scroll_to(page, "All results", 140)
    await shot(page, "results_cards")

    boxes = page.get_by_role("checkbox", name="Compare side by side").filter(visible=True)
    for i in range(min(3, await boxes.count())):
        await boxes.nth(i).click()
        await page.wait_for_timeout(300)
    await page.wait_for_timeout(800)
    await shot(page, "compare_tray")
    tray = page.get_by_role("button", name="Compare 3").filter(visible=True)
    if await tray.count():
        await tray.first.click()
        await page.wait_for_timeout(1500)
        await shot(page, "compare_sheet")
        close = page.get_by_role("button", name="Close").filter(visible=True)
        if await close.count():
            await close.first.click()
            await page.wait_for_timeout(600)

    table = page.get_by_role("button", name="Table view").filter(visible=True)
    if await table.count():
        await table.first.click()
        await page.wait_for_timeout(1200)
        await scroll_to(page, "All results", 140)
        await shot(page, "results_table")
        await page.get_by_role("button", name="Cards view").filter(visible=True).first.click()
        await page.wait_for_timeout(800)

    await scroll_to(page, "My vouchers", 160)
    vouchers = page.get_by_text("My vouchers").filter(visible=True)
    if await vouchers.count():
        await vouchers.first.click()
        await page.wait_for_timeout(800)
    await shot(page, "vouchers")
    await scroll_to(page, "Exchange rate", 500)
    await shot(page, "results_bottom")

    # photo search (Google Cloud Vision identification + "Not right? Try:")
    await page.goto(URL, wait_until="networkidle")
    async with page.expect_file_chooser() as chooser:
        await page.get_by_role("button", name="Search by photo").first.click()
    await (await chooser.value).set_files(str(PHOTO))
    await page.wait_for_timeout(800)
    await shot(page, "photo_chosen", clip={"x": 0, "y": 0, "width": 1440, "height": 420})
    await page.get_by_role("button", name="Search photo").first.click()
    print(f"photo search {await wait_done(page):.1f}s", flush=True)
    await page.wait_for_timeout(3000)
    await shot(page, "photo_results")

    for path, name in (("/recent", "recent"), ("/about", "about"), ("/settings", "settings")):
        await page.goto(URL + path, wait_until="networkidle")
        await page.wait_for_timeout(2500)
        await shot(page, name)
        if path == "/recent":
            await page.get_by_role("tab").filter(has_text="Watching").first.click()
            await page.wait_for_timeout(1500)
            await shot(page, "watchlist")
        if path == "/about":
            await scroll_to(page, "The true total", 110)
            await shot(page, "about_formula")
            await scroll_to(page, "Match strength", 110)
            await shot(page, "about_tiers")
        if path == "/settings":
            test = page.get_by_role("button", name="Test connection").filter(visible=True)
            if await test.count():
                await test.first.click()
                await page.wait_for_timeout(4000)
                await shot(page, "settings_tested")
    await ctx.close()


def phone_trio() -> None:
    """Figure 4.3: home, a comparison and the Best Deal side by side, from the three phone shots."""
    from PIL import Image

    names = ("phone_home", "phone_results_top", "phone_best_deal")
    shots = [Image.open(OUT / f"{n}.png").convert("RGB") for n in names]
    width, gap = 770, 45
    scaled = [im.resize((width, round(im.height * width / im.width))) for im in shots]
    height = min(im.height for im in scaled)
    sheet = Image.new("RGB", (3 * width + 2 * gap, height), "white")
    for i, im in enumerate(scaled):
        sheet.paste(im.crop((0, 0, width, height)), (i * (width + gap), 0))
    sheet.save(OUT / "phone_trio.png")
    print("shot phone_trio", flush=True)


async def phone(browser) -> None:
    ctx = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2.5,
                                    is_mobile=True, has_touch=True, color_scheme="light")
    await ctx.add_init_script(LIGHT)
    page = await ctx.new_page()
    await page.goto(URL, wait_until="networkidle")
    await page.wait_for_timeout(3000)
    await shot(page, "phone_home")
    print(f"phone results in {await name_search(page, QUERY):.1f}s", flush=True)
    await shot(page, "phone_results_top")
    await scroll_to(page, "Best deal", 140)
    await shot(page, "phone_best_deal")
    await scroll_to(page, "All results", 120)
    await shot(page, "phone_cards")
    await ctx.close()
    phone_trio()


async def extras(browser) -> None:
    """Shots that need a scroll fix-up, and photo search recovered through a "Not right? Try:" name."""
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                                    color_scheme="light")
    await ctx.add_init_script(LIGHT)
    page = await ctx.new_page()
    await page.goto(URL, wait_until="networkidle")
    await page.wait_for_timeout(3000)
    await scroll_to(page, "How it works", 90, last=True)
    await shot(page, "home_how")
    await page.goto(URL + "/about", wait_until="networkidle")
    await page.wait_for_timeout(2500)
    await scroll_to(page, "The true total", 110)
    await shot(page, "about_formula")
    await scroll_to(page, "Match strength", 110)
    await shot(page, "about_tiers")

    await page.goto(URL, wait_until="networkidle")
    async with page.expect_file_chooser() as chooser:
        await page.get_by_role("button", name="Search by photo").first.click()
    await (await chooser.value).set_files(str(PHOTO))
    await page.wait_for_timeout(800)
    await shot(page, "photo_chosen", clip={"x": 0, "y": 0, "width": 1440, "height": 180})
    await page.get_by_role("button", name="Search photo").first.click()
    await wait_done(page)
    await page.wait_for_timeout(2500)
    chip = page.get_by_role("button", name="Search for NEW Anker", exact=False).filter(visible=True)
    if not await chip.count():
        chip = page.get_by_role("button").filter(has_text="Anker").filter(visible=True)
    await chip.first.click()
    await page.wait_for_url("**/results/**", timeout=30000)
    await page.wait_for_timeout(1500)
    print(f"photo recovery search {await wait_done(page):.1f}s", flush=True)
    await page.wait_for_timeout(3000)
    await shot(page, "photo_recovered")
    await ctx.close()


async def wait_enriched(page: Page, timeout: float = 200) -> None:
    """Wait until the buying advice has its final wording (rules first, then an AI writer if one is set up)."""
    start = time.perf_counter()
    while time.perf_counter() - start < timeout:
        body = await page.inner_text("body")
        if "Buying advice" in body and "on its way" not in body and "Reading reviews" not in body:
            return
        await page.wait_for_timeout(1000)
    print("enrichment still pending; shooting anyway", flush=True)


async def add_to_basket(page: Page) -> None:
    button = page.get_by_role("button", name="Add to basket").filter(visible=True)
    if await button.count():
        await button.first.click()
        await page.wait_for_timeout(800)


async def features(browser) -> None:
    """The v2 features: buying advice, review insights, too-cheap badge, basket, a TikTok Shop link, languages."""
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                                    color_scheme="light")
    await ctx.add_init_script(LIGHT)
    page = await ctx.new_page()

    print(f"results in {await name_search(page, QUERY):.1f}s", flush=True)
    await wait_enriched(page)
    await shot(page, "advice_top")
    await scroll_to(page, "Buying advice", 120)
    await shot(page, "advice")
    await scroll_to(page, "Review insights", 160)
    await shot(page, "review_insights")
    if await page.get_by_text("Too cheap? Check it").filter(visible=True).count():
        await scroll_to(page, "Too cheap", 300)
        await shot(page, "price_warning")
    await scroll_top(page)
    await add_to_basket(page)
    await name_search(page, SECOND)
    await add_to_basket(page)
    await page.goto(URL + "/basket", wait_until="networkidle")
    await page.wait_for_timeout(2000)
    await shot(page, "basket")
    # the basket as stored on the device, so the plan totals can be checked by hand (TC-23)
    basket = await page.evaluate("localStorage.getItem('pricee.basket.v1')")
    (LIVE / "basket.json").write_text(json.dumps(json.loads(basket or "[]"), indent=1, ensure_ascii=False),
                                      encoding="utf-8")
    plans = await page.inner_text("body")
    (LIVE / "basket_page.txt").write_text(plans, encoding="utf-8")
    await scroll_to(page, "Items (", 120)
    await shot(page, "basket_items")

    tiktok = LIVE / "job_link_tiktok.json"
    if tiktok.is_file():
        url = json.loads(tiktok.read_text(encoding="utf-8"))["source"]["product_url"]
        await page.goto(URL, wait_until="networkidle")
        box = page.get_by_label("Product name or link").filter(visible=True)
        await box.fill(url)
        await box.press("Enter")
        await page.wait_for_url("**/results/**", timeout=30000)
        print(f"tiktok link in {await wait_done(page):.1f}s", flush=True)
        await page.wait_for_timeout(3000)
        await shot(page, "tiktok_link")

    await page.goto(URL + "/settings", wait_until="networkidle")
    await page.wait_for_timeout(1500)
    await scroll_to(page, "Language", 300)
    await shot(page, "settings_language")
    await ctx.close()

    # each language in its own context: the init script would otherwise reset the language on every page load
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                                    color_scheme="light")
    await ctx.add_init_script(LIGHT + "; localStorage.setItem('pricee.lang.v1', 'ms')")
    page = await ctx.new_page()
    await page.goto(URL, wait_until="networkidle")
    await page.wait_for_timeout(2500)
    await shot(page, "home_ms")
    await ctx.close()

    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                                    color_scheme="light")
    await ctx.add_init_script(LIGHT + "; localStorage.setItem('pricee.lang.v1', 'zh')")
    page = await ctx.new_page()
    await page.goto(URL, wait_until="networkidle")
    box = page.get_by_label("商品名称或链接").filter(visible=True)
    await box.fill(QUERY)
    await box.press("Enter")
    await page.wait_for_url("**/results/**", timeout=30000)
    start = time.perf_counter()
    while "已比较" not in await page.inner_text("body") and time.perf_counter() - start < 90:
        await page.wait_for_timeout(500)
    while time.perf_counter() - start < 200:  # the advice in Chinese, in its final wording
        body = await page.inner_text("body")
        if "购买建议" in body and "即将完成" not in body and "正在阅读评价" not in body:
            break
        await page.wait_for_timeout(1000)
    await page.wait_for_timeout(1500)
    await shot(page, "results_zh")
    await ctx.close()

    ctx = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2.5,
                                    is_mobile=True, has_touch=True, color_scheme="light")
    await ctx.add_init_script(LIGHT)
    page = await ctx.new_page()
    await name_search(page, QUERY)
    await wait_enriched(page)
    await scroll_to(page, "Buying advice", 120)
    await shot(page, "phone_advice")
    await page.goto(URL + "/basket", wait_until="networkidle")
    await page.wait_for_timeout(1500)
    await shot(page, "phone_basket")
    await ctx.close()


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        if "extras" in sys.argv:
            await extras(browser)
        elif "features" in sys.argv:
            await features(browser)
        else:
            await desktop(browser)
            await phone(browser)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())

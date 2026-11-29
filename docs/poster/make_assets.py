"""Make the poster's raster assets: desktop screenshots of the running app and Ionicons PNGs.

Needs the backend on :8000 (attached to the Pricee Chrome) serving the exported web app (npm run export:web).
Screenshots are taken in light mode.

    python docs/poster/make_assets.py [shots] [icons]
"""

import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).parent
ASSETS = HERE / "assets"
SHOTS = ASSETS / "screens"
ICONS = ASSETS / "icons"
APP = HERE.parent.parent / "app"
FONT_DIR = APP / "node_modules/@expo/vector-icons/build/vendor/react-native-vector-icons"
URL = "http://127.0.0.1:8000"  # the backend serves the exported web app; local requests need no access key
QUERY = "logitech mx master 3s"
PHOTO = HERE / "assets" / "sample-photo.jpg"

ICON_NAMES = [
    "link-outline", "camera-outline", "git-compare-outline", "sparkles-outline", "receipt-outline",
    "cart-outline", "pricetags-outline", "search-outline", "time-outline", "shield-checkmark-outline",
    "layers-outline", "flash-outline", "checkmark-circle", "globe-outline", "pricetag", "trophy-outline",
    "speedometer-outline", "people-outline", "desktop-outline", "lock-closed-outline", "school-outline",
    "heart-outline", "mail-outline", "person-outline", "eye-off-outline", "analytics-outline",
    "storefront-outline", "cash-outline", "swap-horizontal-outline", "image-outline", "scan-outline",
    "ticket-outline", "airplane-outline", "help-circle-outline", "phone-portrait-outline", "book-outline",
    "warning-outline", "close-circle-outline", "trending-down-outline", "logo-android", "cube-outline",
    "bookmark-outline", "funnel-outline", "images-outline", "pricetag-outline", "checkmark-done-outline",
    "phone-portrait", "code-slash-outline", "trending-up-outline", "chatbubbles-outline", "basket-outline",
    "language-outline", "share-social-outline",
]
COLOURS = {"white": "#FFFFFF", "forest": "#0B3B2E", "green": "#16A34A", "red": "#C00000"}


async def wait_done(page, timeout=90) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < timeout:
        if "Compared" in await page.inner_text("body"):
            return time.perf_counter() - start
        await page.wait_for_timeout(500)
    raise RuntimeError("comparison did not finish")


LIGHT = "localStorage.setItem('pricee.theme.v1', 'light')"  # the app's own theme switch, set before it loads


async def name_search(page, query: str) -> float:
    await page.goto(URL, wait_until="networkidle")
    box = page.get_by_label("Product name or link").filter(visible=True)
    await box.fill(query)
    await box.press("Enter")
    await page.wait_for_url("**/results/**", timeout=30000)
    took = await wait_done(page)
    await page.wait_for_timeout(2500)  # images and count-ups settle
    return took


async def scroll_to(page, text: str, offset: int) -> None:
    """Scroll the app's own scroll view so `text` sits `offset` px below the top of the window."""
    await page.evaluate("""([text, offset]) => {
        const el = [...document.querySelectorAll('div')].find(d => d.textContent.trim().startsWith(text));
        let scroller = el;
        while (scroller && !(scroller.scrollHeight > scroller.clientHeight + 10
               && getComputedStyle(scroller).overflowY !== 'visible')) scroller = scroller.parentElement;
        if (el && scroller) scroller.scrollTop += el.getBoundingClientRect().top - offset;
    }""", [text, offset])
    await page.wait_for_timeout(1200)


async def shots() -> None:
    """Light-mode screenshots of the current web build (served by the backend at URL)."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()

        # desktop results: the grid with trust badges and one "Why this match" panel open
        desk = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                         color_scheme="light")
        await desk.add_init_script(LIGHT)
        page = await desk.new_page()
        print(f"desktop name search {await name_search(page, QUERY):.1f}s")
        why = page.get_by_role("button", name="Why this match").filter(visible=True)
        if await why.count() > 1:
            await why.nth(1).click()
            await page.wait_for_timeout(600)
        await scroll_to(page, "All results", 150)
        await page.screenshot(path=SHOTS / "results.png")

        # photo search: the source card with Google's identification and the "Not right? Try:" names
        await page.set_viewport_size({"width": 1440, "height": 1000})
        await page.goto(URL, wait_until="networkidle")
        async with page.expect_file_chooser() as chooser:
            await page.get_by_role("button", name="Search by photo").first.click()
        await (await chooser.value).set_files(str(PHOTO))
        await page.wait_for_timeout(800)
        await page.get_by_role("button", name="Search photo").first.click()
        print(f"photo search {await wait_done(page):.1f}s")
        await page.wait_for_timeout(2500)
        # (earlier screens stay mounted but hidden, so only visible elements count)
        top = await page.get_by_text("Comparing what is in your photo").filter(visible=True).first.bounding_box()
        bottom = await page.get_by_text("Compared 5 platforms").filter(visible=True).first.bounding_box()
        left = await page.get_by_text("YOUR PHOTO").filter(visible=True).first.bounding_box()
        await page.screenshot(path=SHOTS / "photo.png", clip={
            "x": left["x"] - 28, "y": top["y"] - 34, "width": 1060, "height": bottom["y"] - top["y"] + 18})
        await desk.close()

        # phone width: the same app as on Android, light, at 3x for print
        phone = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                          is_mobile=True, has_touch=True, color_scheme="light")
        await phone.add_init_script(LIGHT)
        page = await phone.new_page()
        print(f"phone name search {await name_search(page, QUERY):.1f}s")
        await scroll_to(page, "Best deal", 140)
        await page.screenshot(path=SHOTS / "phone.png")
        await phone.close()
        await browser.close()


async def icons() -> None:
    glyphs = json.loads((FONT_DIR / "glyphmaps/Ionicons.json").read_text(encoding="utf-8"))
    font = (FONT_DIR / "Fonts/Ionicons.ttf").as_uri()
    cells = "".join(
        f'<div class="i" id="{name}--{colour}" style="color:{hex_}">&#{glyphs[name]};</div>'
        for name in ICON_NAMES for colour, hex_ in COLOURS.items()
    )
    html = f"""<html><head><style>
      @font-face {{ font-family: Ionicons; src: url('{font}'); }}
      body {{ margin: 0; background: transparent; }}
      .i {{ font-family: Ionicons; font-size: 440px; width: 512px; height: 512px; line-height: 512px;
           text-align: center; display: inline-block; }}
    </style></head><body>{cells}</body></html>"""
    page_file = ICONS.parent / "_icons.html"
    ICONS.mkdir(parents=True, exist_ok=True)
    page_file.write_text(html, encoding="utf-8")
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 1024, "height": 1024})
            await page.goto(page_file.as_uri())
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(300)
            for name in ICON_NAMES:
                for colour in COLOURS:
                    el = page.locator(f'[id="{name}--{colour}"]')
                    await el.screenshot(path=ICONS / f"{name}--{colour}.png", omit_background=True)
            await browser.close()
    finally:
        page_file.unlink(missing_ok=True)
    print(f"{len(ICON_NAMES) * len(COLOURS)} icons")


async def main() -> None:
    which = set(sys.argv[1:]) or {"shots", "icons"}
    if "icons" in which:
        await icons()
    if "shots" in which:
        await shots()


asyncio.run(main())

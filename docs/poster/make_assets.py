"""Make the poster's raster assets: desktop screenshots of the running app and Ionicons PNGs.

Needs the backend on :8000 (attached to the Pricee Chrome) and Expo web on :8081.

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
URL = "http://localhost:8081"
LINK = "https://www.lazada.com.my/products/pdp-i14931178485-s128336167626.html"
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
]
COLOURS = {"white": "#FFFFFF", "forest": "#0B3B2E", "green": "#16A34A", "red": "#C00000"}


async def wait_done(page, timeout=90) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < timeout:
        if "Compared" in await page.inner_text("body"):
            return time.perf_counter() - start
        await page.wait_for_timeout(500)
    raise RuntimeError("comparison did not finish")


async def shots() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)

        await page.goto(URL, wait_until="networkidle")
        await page.wait_for_timeout(2500)
        await page.screenshot(path=SHOTS / "home.png")

        await page.get_by_label("Product link").fill(LINK)
        await page.get_by_role("button", name="Compare", exact=True).first.click()
        took = await wait_done(page)
        await page.wait_for_timeout(2500)
        await page.screenshot(path=SHOTS / "results.png")
        print(f"link comparison {took:.1f}s")

        await page.goto(URL, wait_until="networkidle")
        await page.wait_for_timeout(1000)
        async with page.expect_file_chooser() as chooser:
            await page.get_by_role("button", name="Search by photo").first.click()
        await (await chooser.value).set_files(str(PHOTO))
        await page.wait_for_timeout(800)
        await page.get_by_role("button", name="Search photo").first.click()
        took = await wait_done(page)
        await page.wait_for_timeout(2500)
        await page.set_viewport_size({"width": 1440, "height": 1000})
        await page.wait_for_timeout(800)
        await page.screenshot(path=SHOTS / "photo.png")
        print(f"photo comparison {took:.1f}s")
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

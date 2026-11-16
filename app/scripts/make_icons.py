"""Render the Pricee app icon, Android adaptive icon layers, splash mark and favicon.

The mark matches the in-app logo (src/components/shell/Logo.tsx): an Ionicons price tag in a tile
tilted by -8 degrees, in the app's emerald/forest palette.

    backend/.venv/Scripts/python.exe app/scripts/make_icons.py
"""

import asyncio
import base64
import json
from pathlib import Path

from playwright.async_api import async_playwright

APP = Path(__file__).resolve().parent.parent
OUT = APP / "assets" / "images"
FONTS = APP / "node_modules/@expo/vector-icons/build/vendor/react-native-vector-icons"
FOREST, EMERALD, MINT = "#0B3B2E", "#16A34A", "#ECFDF3"
GRADIENT = f"linear-gradient(135deg, {FOREST} 0%, #0F5132 45%, {EMERALD} 100%)"


def tag(size: int, colour: str) -> str:
    return f'<span class="ion" style="font-size:{size}px;color:{colour}">{{TAG}}</span>'


def tile(size: int, glyph: int, fill: str, colour: str, radius: float = 0.27) -> str:
    return (f'<div class="tile" style="width:{size}px;height:{size}px;border-radius:{size * radius}px;'
            f'background:{fill}">{tag(glyph, colour)}</div>')


# name -> (canvas px, background css or None for transparent, inner html)
ICONS = {
    "icon.png": (1024, GRADIENT, tile(560, 330, "#FFFFFF", EMERALD)),
    "android-icon-background.png": (1024, GRADIENT, ""),
    # adaptive foreground: keep the mark inside the 66% safe zone (676 px of 1024)
    "android-icon-foreground.png": (1024, None, tile(470, 280, "#FFFFFF", EMERALD)),
    "android-icon-monochrome.png": (1024, None, tag(430, "#FFFFFF")),
    "splash-icon.png": (512, None, tile(360, 212, "#FFFFFF", EMERALD)),
    "favicon.png": (96, None, tile(78, 50, EMERALD, "#FFFFFF", 0.24)),
}


async def main() -> None:
    glyph = json.loads((FONTS / "glyphmaps/Ionicons.json").read_text(encoding="utf-8"))["pricetag"]
    # inline the font: pages built with set_content cannot load file:// URLs
    font = "data:font/ttf;base64," + base64.b64encode((FONTS / "Fonts/Ionicons.ttf").read_bytes()).decode()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for name, (size, background, inner) in ICONS.items():
            page = await browser.new_page(viewport={"width": size, "height": size})
            html = f"""<html><head><style>
              @font-face {{ font-family: Ionicons; src: url('{font}'); }}
              html, body {{ margin: 0; width: {size}px; height: {size}px; background: {background or 'transparent'}; }}
              body {{ display: flex; align-items: center; justify-content: center; }}
              .tile {{ display: flex; align-items: center; justify-content: center; transform: rotate(-8deg);
                       box-shadow: 0 {size // 60}px {size // 20}px rgba(0, 0, 0, 0.18); }}
              .ion {{ font-family: Ionicons; line-height: 1; display: block; }}
            </style></head><body>{inner.replace('{TAG}', f'&#{glyph};')}</body></html>"""
            await page.set_content(html)
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(200)
            await page.screenshot(path=OUT / name, omit_background=background is None)
            await page.close()
            print("wrote", name)
        await browser.close()


asyncio.run(main())

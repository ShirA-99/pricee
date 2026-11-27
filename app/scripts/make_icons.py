"""Render the Pricee app icon, Android adaptive icon layers, splash mark and favicon.

The mark is the "speed tag" (concept A in scripts/logo_concepts.py): a price tag with a white P, tilted up and to
the right, leaving two fading copies of itself behind, in an emerald gradient. The same paths are drawn in the app
by src/components/shell/LogoMark.tsx; keep the two in step.

    backend/.venv/Scripts/python.exe app/scripts/make_icons.py
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

APP = Path(__file__).resolve().parent.parent
OUT = APP / "assets" / "images"

# Tag pointing right in local coordinates (0..276 x 0..140): rounded body, pointed tip, hole near the tip.
TAG = "M26 0 H196 Q206 0 213 7 L263 57 Q276 70 263 83 L213 133 Q206 140 196 140 H26 Q0 140 0 114 V26 Q0 0 26 0 Z"
# A heavy geometric P (outline plus counter, even-odd), centred on the tag body.
P = "M60 26 H112 A27 27 0 0 1 112 80 H86 V112 H60 Z M86 46 H110 A7 7 0 0 1 110 60 H86 Z"
HOLE = (222, 70, 12)
STOPS = ("#86EFAC", "#16A34A", "#0B3B2E")
PLACE = "translate(298 225) rotate(-36) translate(-128 -70)"  # tag and trail centred in a 512 x 512 canvas
SOLO = "translate(248 262) rotate(-36) translate(-128 -70)"  # the tag alone, centred (favicon)


def mark(uid: str, mono: bool = False, trail: bool = True) -> str:
    """The mark in a 512 x 512 viewBox. `mono`: one white silhouette with the P and hole cut out (Android themed
    icons use only the alpha channel). `trail=False`: the tag alone, for sizes too small to show the copies."""
    cx, cy, r = HOLE
    if mono:
        cut = (f'<mask id="m{uid}"><rect x="-200" y="-200" width="700" height="600" fill="#fff"/>'
               f'<path d="{P}" fill="#000" fill-rule="evenodd"/><circle cx="{cx}" cy="{cy}" r="{r}" fill="#000"/></mask>')
        return (f'<defs>{cut}</defs><g transform="{PLACE}"><g mask="url(#m{uid})">'
                f'<path d="{TAG}" fill="#fff" opacity="0.3" transform="translate(-118 0)"/>'
                f'<path d="{TAG}" fill="#fff" opacity="0.6" transform="translate(-60 0)"/>'
                f'<path d="{TAG}" fill="#fff"/></g></g>')
    grad = (f'<linearGradient id="g{uid}" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="{STOPS[0]}"/>'
            f'<stop offset="0.55" stop-color="{STOPS[1]}"/><stop offset="1" stop-color="{STOPS[2]}"/></linearGradient>')
    copies = (f'<path d="{TAG}" fill="url(#g{uid})" opacity="0.22" transform="translate(-118 0)"/>'
              f'<path d="{TAG}" fill="url(#g{uid})" opacity="0.45" transform="translate(-60 0)"/>') if trail else ""
    return (f'<defs>{grad}</defs><g transform="{PLACE if trail else SOLO}">{copies}'
            f'<path d="{TAG}" fill="url(#g{uid})"/>'
            f'<path d="{P}" fill="#fff" fill-rule="evenodd"/><circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff"/></g>')


def svg(size: int, scale: float = 1.0, tile: str | None = None, radius: float = 116, mono: bool = False,
        trail: bool = True) -> str:
    """`scale` shrinks the mark about the centre (adaptive icons keep it in the safe zone)."""
    background = f'<rect width="512" height="512" rx="{radius}" fill="{tile}"/>' if tile else ""
    inner = f'<g transform="translate(256 256) scale({scale}) translate(-256 -256)">{mark(str(size), mono, trail)}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="{size}" height="{size}">'
            f'{background}{inner}</svg>')


# name -> (canvas px, page background or None for transparent, svg)
ICONS = {
    "icon.png": (1024, "#FFFFFF", svg(1024, 1.04)),
    "android-icon-background.png": (1024, "#FFFFFF", ""),
    # adaptive foreground: the launcher crops to a circle or squircle, so keep the mark inside the 66% safe zone
    "android-icon-foreground.png": (1024, None, svg(1024, 0.72)),
    "android-icon-monochrome.png": (1024, None, svg(1024, 0.72, mono=True)),
    # splash sits on the forest background: the mark on a white tile, like the footer lockup
    "splash-icon.png": (512, None, svg(512, 0.94, tile="#FFFFFF")),
    "favicon.png": (96, None, svg(96, 1.42, tile="#FFFFFF", radius=110, trail=False)),
}


async def main() -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for name, (size, background, inner) in ICONS.items():
            page = await browser.new_page(viewport={"width": size, "height": size})
            await page.set_content(f"""<html><head><style>
              html, body {{ margin: 0; width: {size}px; height: {size}px; background: {background or 'transparent'}; }}
              svg {{ display: block; }}
            </style></head><body>{inner}</body></html>""")
            await page.screenshot(path=OUT / name, omit_background=background is None)
            await page.close()
            print("wrote", name)
        await browser.close()


asyncio.run(main())

"""Render Pricee logo concepts (app icon, wordmark lockup, favicon) for the student to choose from.

Direction (student's reference): a fast-moving price tag with a "P" inside, on a light background.
The marks are original: the tag leaves fading "ghost" copies of itself (or motion lines) as it shoots up-right.

    backend/.venv/Scripts/python.exe app/scripts/logo_concepts.py      (writes ../logo-concepts/*.png)
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

APP = Path(__file__).resolve().parent.parent
OUT = APP.parent.parent / "logo-concepts"

PALETTES = {
    "emerald": {"stops": ["#86EFAC", "#16A34A", "#0B3B2E"], "ink": "#0F1A14"},
    "warm": {"stops": ["#FBBF24", "#F43F5E", "#C026D3"], "ink": "#1E1B4B"},
}

# A tag pointing right in local coordinates (0..270 x 0..140): rounded body, pointed tip, hole near the tip.
TAG = "M26 0 H196 Q206 0 213 7 L263 57 Q276 70 263 83 L213 133 Q206 140 196 140 H26 Q0 140 0 114 V26 Q0 0 26 0 Z"
P_GLYPH = ('<text x="98" y="112" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-weight="900" '
           'font-size="122" fill="#fff">P</text>')
HOLE = '<circle cx="222" cy="70" r="12" fill="#fff"/>'


def gradient(gid: str, stops: list[str]) -> str:
    return (f'<linearGradient id="{gid}" x1="0" y1="1" x2="1" y2="0">'
            f'<stop offset="0" stop-color="{stops[0]}"/><stop offset="0.55" stop-color="{stops[1]}"/>'
            f'<stop offset="1" stop-color="{stops[2]}"/></linearGradient>')


def mark(style: str, palette: str, uid: str) -> str:
    """The mark on a transparent 512 x 512 canvas."""
    stops = PALETTES[palette]["stops"]
    g = f"g{uid}"
    defs = f"<defs>{gradient(g, stops)}</defs>"
    tag = f'<path d="{TAG}" fill="url(#{g})"/>'
    if style == "ghosts":
        trail = (f'<path d="{TAG}" fill="url(#{g})" opacity="0.22" transform="translate(-118 0)"/>'
                 f'<path d="{TAG}" fill="url(#{g})" opacity="0.45" transform="translate(-60 0)"/>')
    elif style == "lines":
        trail = "".join(
            f'<line x1="{x1}" y1="{y}" x2="-14" y2="{y}" stroke="url(#{g})" stroke-width="16" '
            f'stroke-linecap="round" opacity="{o}"/>'
            for x1, y, o in ((-120, 30, 0.45), (-160, 70, 0.7), (-96, 110, 0.45)))
    else:
        trail = ""
    body = f"{trail}{tag}{P_GLYPH}{HOLE}"
    return f'{defs}<g transform="translate(258 262) rotate(-36) translate(-128 -70)">{body}</g>'


def svg(style: str, palette: str, size: int, tile: str | None = None, uid: str = "") -> str:
    background = f'<rect width="512" height="512" rx="116" fill="{tile}"/>' if tile else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="{size}" height="{size}">'
            f'{background}{mark(style, palette, uid or f"{style}{palette}{size}")}</svg>')


CONCEPTS = {
    "A": ("Speed tag (emerald)", "ghosts", "emerald"),
    "B": ("Speed tag (warm)", "ghosts", "warm"),
    "C": ("Motion-line tag (emerald)", "lines", "emerald"),
}


def concept_html(key: str) -> str:
    name, style, palette = CONCEPTS[key]
    ink = PALETTES[palette]["ink"]
    return f"""
    <div class="concept">
      <div class="title">Concept {key}: {name}</div>
      <div class="row">
        <div class="cell">{svg(style, palette, 260, tile="#FFFFFF")}<div class="cap">App icon</div></div>
        <div class="cell">
          <div class="lockup light">{svg(style, palette, 96)}<span style="color:{ink}">Pricee</span></div>
          <div class="lockup dark">{svg(style, palette, 96, tile="#FFFFFF")}<span>Pricee</span></div>
          <div class="cap">Wordmark on light and dark</div>
        </div>
        <div class="cell">
          <div class="favs">{svg(style, palette, 32, tile="#FFFFFF")}{svg(style, palette, 48, tile="#FFFFFF")}</div>
          <div class="cap">Favicon 32 / 48 px</div>
        </div>
      </div>
    </div>"""


CSS = """
  body { margin: 0; padding: 32px; background: #EEF2F0; font-family: 'Segoe UI', Arial, sans-serif; color: #0F1A14; }
  .concept { background: #fff; border-radius: 20px; padding: 24px 28px; margin-bottom: 24px;
             box-shadow: 0 6px 24px rgba(0,0,0,.06); width: 1040px; }
  .title { font-size: 26px; font-weight: 800; margin-bottom: 12px; }
  .row { display: flex; gap: 36px; align-items: center; }
  .cell { display: flex; flex-direction: column; gap: 14px; align-items: flex-start; }
  .cell > svg { border: 1px solid #E3E8E5; border-radius: 60px; }
  .cap { font-size: 15px; color: #56665D; }
  .lockup { display: flex; align-items: center; gap: 6px; padding: 12px 26px 12px 12px; border-radius: 16px; width: 330px; }
  .lockup span { font-size: 54px; font-weight: 800; letter-spacing: -1.5px; }
  .light { background: #fff; border: 1px solid #E3E8E5; }
  .dark { background: #0B3B2E; } .dark span { color: #fff; } .dark svg { margin-right: 10px; }
  .favs { display: flex; gap: 18px; align-items: end; padding: 20px; background: #DDE4E0; border-radius: 12px; }
"""


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1120, "height": 400}, device_scale_factor=1.5)
        for key in CONCEPTS:
            await page.set_content(f"<html><head><style>{CSS}</style></head><body>{concept_html(key)}</body></html>")
            await page.locator(".concept").screenshot(path=OUT / f"concept_{key}.png")
        await page.set_content(f"<html><head><style>{CSS}</style></head><body>"
                               + "".join(concept_html(k) for k in CONCEPTS) + "</body></html>")
        await page.screenshot(path=OUT / "concepts_v2_all.png", full_page=True)
        await browser.close()
    print("written to", OUT)


if __name__ == "__main__":
    asyncio.run(main())

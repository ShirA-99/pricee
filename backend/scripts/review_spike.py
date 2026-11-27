"""Find where each marketplace's product page loads its reviews from (review insights).

    .venv/Scripts/python.exe scripts/review_spike.py OUT_DIR

Opens one product page per marketplace in the attached Pricee Chrome, scrolls to the reviews like a shopper,
and saves every JSON response whose URL looks review-related. One page at a time, with pauses.
"""

import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.browser import BrowserPool, listening  # noqa: E402

LIVE = Path(__file__).resolve().parents[2] / "docs" / "report" / "assets" / "live" / "job_link_shopee.json"
REVIEWISH = re.compile(r"rating|review|feedback|evaluat|comment|rate", re.I)


def product_urls() -> dict[str, str]:
    job = json.loads(LIVE.read_text(encoding="utf-8"))
    urls: dict[str, str] = {}
    for r in job["results"]:
        urls.setdefault(r["listing"]["platform"], r["listing"]["product_url"])
    return urls


async def spike(pool: BrowserPool, out: Path, platform: str, url: str) -> None:
    hits: list[dict] = []

    async def on_response(response) -> None:
        if not REVIEWISH.search(response.url) or "json" not in response.headers.get("content-type", "") and \
                "javascript" not in response.headers.get("content-type", ""):
            return
        try:
            text = await response.text()
        except Exception:  # noqa: BLE001
            return
        entry = {"url": response.url[:400], "status": response.status, "size": len(text)}
        if len(text) > 800:
            fn = out / f"{platform}_{len(hits)}.json"
            fn.write_text(text, encoding="utf-8")
            entry["saved"] = fn.name
        hits.append(entry)

    async with pool.page(f"review-spike-{platform}", block_resources=False) as page, \
            listening(page, "response", on_response):
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(4)
        for _ in range(12):
            await page.mouse.wheel(0, 900)
            await asyncio.sleep(1.2)
        await asyncio.sleep(3)
        await page.screenshot(path=out / f"{platform}.png")
    print(platform, url[:90])
    for h in hits:
        print("   ", h["status"], h["size"], h.get("saved", ""), h["url"][:180])


async def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[2:])
    pool = BrowserPool(Path(".data/unused"), cdp_url="http://127.0.0.1:9222")
    try:
        for platform, url in product_urls().items():
            if only and platform not in only:
                continue
            await spike(pool, out, platform, url)
            await asyncio.sleep(8)
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())

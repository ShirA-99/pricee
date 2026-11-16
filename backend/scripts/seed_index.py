"""Pre-fill the visual index (FAISS) so photo search can recognise more products (Doc I §2.2.2).

Searches a few queries per in-scope category on Lazada and AliExpress (no login needed), embeds each
listing's image with CLIP and adds it to the index. Stop the backend first: both write the same index.

    python scripts/seed_index.py                 # default queries
    python scripts/seed_index.py "anker charger" "cosrx toner"
"""

import asyncio
import sys
import time

from app.adapters.aliexpress import AliExpressAdapter
from app.adapters.base import SearchQuery
from app.adapters.browser import BrowserPool
from app.adapters.lazada import LazadaAdapter
from app.config import settings
from app.matching.embeddings import Encoders
from app.matching.images import ImageVectors
from app.visual.index import VisualIndex

QUERIES = {
    "electronics": ["anker power bank", "baseus charger", "wireless earbuds", "ugreen usb c cable",
                    "jbl bluetooth speaker", "xiaomi smart band"],
    "fashion": ["oversized t-shirt", "nike sneakers", "uniqlo hoodie", "canvas tote bag", "baseball cap"],
    "household": ["dish drying rack", "storage box", "thermos flask", "non stick frying pan", "shoe rack"],
    "beauty": ["cosrx snail essence", "hada labo lotion", "biore sunscreen", "laneige lip sleeping mask",
               "the ordinary niacinamide"],
}
PAUSE_SECONDS = 2  # between searches, to stay polite


async def main(queries: list[str]) -> None:
    encoders = Encoders(settings.text_model, settings.image_model)
    images = ImageVectors(encoders)
    index = VisualIndex(settings.data_dir / "visual-index")
    before = len(index)
    # Own profile, so it never touches the logged-in Chrome the backend may be attached to.
    browser = BrowserPool(settings.data_dir / "seed-profile", headless=True, channel=settings.browser_channel)
    adapters = [LazadaAdapter(browser), AliExpressAdapter(browser)]
    try:
        for i, query in enumerate(queries, 1):
            for adapter in adapters:
                started = time.perf_counter()
                try:
                    listings = await adapter.search(SearchQuery(query, limit=20))
                except Exception as exc:  # one blocked search shouldn't stop the run
                    print(f"[{i}/{len(queries)}] {adapter.platform:<10} {query!r}: failed ({exc.__class__.__name__})")
                    continue
                vectors = await images.for_urls([item.image_url for item in listings])
                added = index.add(listings, vectors)
                print(f"[{i}/{len(queries)}] {adapter.platform:<10} {query!r}: {len(listings)} listings, "
                      f"+{added} indexed ({time.perf_counter() - started:.1f}s)")
                await asyncio.sleep(PAUSE_SECONDS)
    finally:
        index.save()
        await browser.close()
    print(f"Visual index: {before} → {len(index)} products ({settings.data_dir / 'visual-index'})")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or [q for qs in QUERIES.values() for q in qs]))

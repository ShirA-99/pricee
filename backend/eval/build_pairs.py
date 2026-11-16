"""Build the matching evaluation set (Doc I objective 5): ~200 (source, candidate) pairs with raw features.

For each query, the top Shopee (or Lazada) listing becomes the source; the real pipeline searches every
connected platform with the source's search terms, and the top candidates per platform are stored with
their uncalibrated similarity features. Labels are added by hand with eval/label_server.py.

    python -m eval.build_pairs                # all default queries; resumes if pairs.json exists
    python -m eval.build_pairs --per-platform 3

Uses the logged-in Chrome when PRICEE_BROWSER_CDP_URL is set (Shopee/Taobao included); otherwise Lazada and
AliExpress only.
"""

import argparse
import asyncio
import json
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from app.adapters.aliexpress import AliExpressAdapter
from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery
from app.adapters.browser import BrowserPool
from app.adapters.lazada import LazadaAdapter
from app.adapters.shopee import ShopeeAdapter
from app.adapters.taobao import TaobaoAdapter
from app.config import settings
from app.extraction.normalizer import build_search_terms
from app.extraction.translate import Translator
from app.extraction.url_parser import parse_source_url
from app.matching.embeddings import Encoders
from app.matching.images import ImageVectors
from app.matching.ml_matcher import MlMatcher
from app.schemas import InputType, ProductListing, SourceProduct

PAIRS = Path(__file__).with_name("pairs.json")

# Branded items likely to be sold on several platforms, covering the four in-scope categories.
QUERIES = {
    "electronics": ["anker nano power bank", "baseus 65w gan charger", "xiaomi redmi buds 6",
                    "ugreen usb c cable 100w", "jbl go 4 speaker", "logitech m331 mouse"],
    "fashion": ["crocs classic clog", "converse chuck 70", "casio f91w watch", "uniqlo airism t-shirt"],
    "household": ["thermos food jar", "lock and lock food container", "tupperware water bottle",
                  "dish drying rack stainless", "philips steam iron"],
    "beauty": ["cosrx snail 96 mucin essence", "hada labo gokujyun lotion", "biore uv aqua rich",
               "laneige lip sleeping mask", "the ordinary niacinamide"],
}
# Second pass, to reach ~200 pairs when some platforms are blocked.
QUERIES_EXTRA = {
    "electronics": ["anker magnetic power bank", "baseus usb c hub", "soundcore earbuds", "xiaomi power bank 20000",
                    "logitech pebble mouse"],
    "fashion": ["nike everyday socks", "adidas adilette slides", "fila disruptor", "vans old skool"],
    "household": ["ikea storage box", "lock and lock tumbler", "philips air fryer", "tefal frying pan"],
    "beauty": ["senka perfect whip", "nivea men face wash", "cetaphil gentle cleanser", "garnier micellar water"],
}
PAUSE_SECONDS = 3


def compact(listing: ProductListing) -> dict:
    return listing.model_dump(mode="json", include={"platform", "product_id", "title", "image_url", "product_url",
                                                    "price", "currency", "brand_model"})


def load() -> dict:
    if PAIRS.exists():
        return json.loads(PAIRS.read_text(encoding="utf-8"))
    return {"meta": {}, "pairs": []}


def save(data: dict) -> None:
    data["meta"].update({"updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                         "text_model": settings.text_model, "image_model": settings.image_model,
                         "pairs": len(data["pairs"])})
    PAIRS.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


async def pick_source(query: str, adapters: list[PlatformAdapter], blocked: set[str]) -> ProductListing | None:
    """Top listing for the query from the first platform that answers: Shopee, then Lazada, then AliExpress.

    Shopee/Lazada sources get their full product page (specs, shipping); AliExpress has no source-link support,
    so its search listing is used as is. Matching is evaluated the same way whichever platform the source is on.
    """
    order = [a for a in adapters if a.platform in ("shopee", "lazada", "aliexpress") and a.platform not in blocked]
    for adapter in order:
        try:
            [hit] = await adapter.search(SearchQuery(query, limit=1))
            if adapter.platform == "aliexpress":
                return hit
            return await adapter.get_product(parse_source_url(hit.product_url, ["shopee.com.my", "lazada.com.my"]))
        except AdapterError as exc:
            blocked.add(adapter.platform)
            print(f"   {adapter.platform}: blocked, skipping it from now on ({exc})")
        except Exception as exc:
            print(f"   {adapter.platform}: no source ({exc.__class__.__name__})")
    return None


async def build(per_platform: int, extra: bool) -> None:
    data = load()
    done = {p["query"] for p in data["pairs"]}
    attached = bool(settings.browser_cdp_url)
    browser = BrowserPool(settings.data_dir / "seed-profile", channel=settings.browser_channel,
                          cdp_url=settings.browser_cdp_url)
    targets: list[PlatformAdapter] = [LazadaAdapter(browser), AliExpressAdapter(browser)]
    if attached:
        targets = [ShopeeAdapter(browser), TaobaoAdapter(browser), *targets]
    # A platform that reports a block (login wall, verification) is left alone for the rest of the run.
    blocked: set[str] = set()

    encoders = Encoders(settings.text_model, settings.image_model)
    matcher = MlMatcher(settings, encoders, ImageVectors(encoders), Translator(settings.translation_model))
    try:
        query_sets = [QUERIES, QUERIES_EXTRA] if extra else [QUERIES]
        for category, query in ((c, q) for qs in query_sets for c, items in qs.items() for q in items):
            if query in done:
                continue
            started = time.perf_counter()
            listing = await pick_source(query, targets, blocked)
            if listing is None:
                print(f"{query!r}: no source available")
                continue
            source = SourceProduct(
                input_type=InputType.LINK, title=listing.title, platform=listing.platform,
                product_id=listing.product_id, product_url=listing.product_url, image_url=listing.image_url,
                brand_model=listing.brand_model, specifications=listing.specifications,
                category=listing.category, search_terms=build_search_terms(listing.title, listing.brand_model),
            )
            candidates: list[ProductListing] = []
            for adapter in targets:
                if adapter.platform in blocked:
                    continue
                await asyncio.sleep(PAUSE_SECONDS)
                try:
                    found = await adapter.search(SearchQuery(source.search_terms, limit=per_platform + 1))
                except AdapterError as exc:
                    blocked.add(adapter.platform)
                    print(f"   {adapter.platform}: blocked, skipping it from now on ({exc})")
                    continue
                except Exception as exc:
                    print(f"   {adapter.platform}: failed ({exc.__class__.__name__})")
                    continue
                found = [f for f in found if f.product_id != listing.product_id][:per_platform]
                candidates += found
            features = await matcher.features(source, candidates)
            for candidate, feature in zip(candidates, features, strict=True):
                data["pairs"].append({
                    "id": f"{listing.platform}-{listing.product_id}--{candidate.platform}-{candidate.product_id}",
                    "query": query,
                    "category": category,
                    "source": compact(listing),
                    "candidate": compact(candidate),
                    "features": asdict(feature),
                    "label": None,
                })
            save(data)
            print(f"{query!r}: source on {listing.platform}, {len(candidates)} pairs "
                  f"({time.perf_counter() - started:.0f}s) — total {len(data['pairs'])}")
    finally:
        await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-platform", type=int, default=3)
    parser.add_argument("--extra", action="store_true", help="also run the second query set (QUERIES_EXTRA)")
    args = parser.parse_args()
    asyncio.run(build(args.per_platform, args.extra))

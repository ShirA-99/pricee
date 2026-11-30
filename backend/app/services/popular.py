"""Well-known products for the home page's 'Popular to compare' grid, with their latest comparison.

A fixed list of products Malaysian shoppers often buy, six per category. When a name search for one of them
finishes (from a shopper, or from scripts/warm_popular.py before a demo), its Best Deal is remembered here, so the
home page can show a real photo and the lowest true total, and tapping the card runs the same name search, which
the one-hour listing cache answers at once. Only public listing data is kept. Entries expire after 24 h.
"""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import diskcache
from pydantic import BaseModel

from app.schemas import ComparisonJob, InputType, Platform

KEY = "popular:v1"

# (search name, category). The search name is what is typed into Pricee: brand and model, short.
POPULAR: list[tuple[str, str]] = [
    ("Anker A1638 power bank", "electronics"),
    ("Xiaomi Smart Band 9", "electronics"),
    ("JBL Flip 6", "electronics"),
    ("Logitech MX Master 3S", "electronics"),
    ("Baseus 65W GaN charger", "electronics"),
    ("Ugreen USB C cable 100W", "electronics"),
    ("Casio F-91W", "fashion"),
    ("Crocs Classic Clog", "fashion"),
    ("Nike Air Force 1", "fashion"),
    ("Converse Chuck Taylor All Star", "fashion"),
    ("Uniqlo AIRism T-shirt", "fashion"),
    ("New Era 9FORTY cap", "fashion"),
    ("Philips air fryer HD9252", "household"),
    ("Tefal non-stick frying pan 28cm", "household"),
    ("Thermos vacuum flask 500ml", "household"),
    ("Xiaomi robot vacuum", "household"),
    ("Lock & Lock food container set", "household"),
    ("Deerma humidifier", "household"),
    ("COSRX snail mucin essence", "beauty"),
    ("Laneige lip sleeping mask", "beauty"),
    ("Hada Labo Gokujyun lotion", "beauty"),
    ("Biore UV Aqua Rich sunscreen", "beauty"),
    ("The Ordinary Niacinamide 10%", "beauty"),
    ("Cetaphil gentle skin cleanser", "beauty"),
]
_BY_NAME = {name.lower(): (name, category) for name, category in POPULAR}


class PopularEntry(BaseModel):
    query: str
    category: str
    platform: Platform
    product_id: str
    title: str  # the Best Deal's listing title
    image_url: str | None
    product_url: str
    best_total_myr: Decimal
    found_at: datetime


class PopularLog:
    def __init__(self, cache: diskcache.Cache | None = None, keep: timedelta = timedelta(hours=24)) -> None:
        self._cache = cache
        self._keep = keep
        self._lock = threading.Lock()
        stored = cache.get(KEY) if cache is not None else None
        self._entries = {e["query"].lower(): PopularEntry.model_validate(e) for e in stored or []}

    def record(self, job: ComparisonJob) -> PopularEntry | None:
        """Remembers a finished name search for one of the listed products, if it found a Best Deal with a photo."""
        if job.input_type != InputType.TEXT or job.source is None:
            return None
        known = _BY_NAME.get(job.source.title.strip().lower())
        best = next((r for r in job.results if r.is_best_deal), None)
        if known is None or best is None or not best.listing.image_url:
            return None
        entry = PopularEntry(query=known[0], category=known[1], platform=best.listing.platform,
                             product_id=best.listing.product_id, title=best.listing.title,
                             image_url=best.listing.image_url, product_url=best.listing.product_url,
                             best_total_myr=best.landed_cost.total_myr, found_at=job.completed_at or datetime.now(UTC))
        with self._lock:
            self._entries[entry.query.lower()] = entry
            if self._cache is not None:
                self._cache.set(KEY, [e.model_dump(mode="json") for e in self._entries.values()])
        return entry

    def entries(self, category: str | None = None) -> list[PopularEntry]:
        """Fresh entries in the list's order, optionally for one category."""
        cutoff = datetime.now(UTC) - self._keep
        with self._lock:
            found = [self._entries.get(name.lower()) for name, cat in POPULAR if not category or cat == category]
        return [e for e in found if e is not None and e.found_at >= cutoff]

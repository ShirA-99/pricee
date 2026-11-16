"""Savings found by recent comparisons, for the home page's "Biggest savings found" and ticker.

A deal is recorded when a comparison's Best Deal is cheaper than the shopper's own link. Only public listing data
is kept (titles, images, platforms, totals); nothing about who searched. Entries expire after 24 h.
"""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import diskcache
from pydantic import BaseModel

from app.schemas import ComparisonJob, Platform

KEY = "deals:v1"


class Deal(BaseModel):
    title: str
    image_url: str | None
    source_platform: Platform
    source_total_myr: Decimal
    best_platform: Platform
    best_title: str
    best_url: str
    best_total_myr: Decimal
    saving_myr: Decimal
    saving_percent: float
    found_at: datetime


class DealLog:
    def __init__(self, cache: diskcache.Cache | None = None, keep: timedelta = timedelta(hours=24),
                 max_items: int = 50) -> None:
        self._cache = cache
        self._keep = keep
        self._max = max_items
        self._lock = threading.Lock()
        stored = cache.get(KEY) if cache is not None else None
        self._deals = [Deal.model_validate(d) for d in stored or []]

    def record(self, job: ComparisonJob) -> Deal | None:
        source = next((r for r in job.results if r.is_source), None)
        best = next((r for r in job.results if r.is_best_deal), None)
        if source is None or best is None or best.is_source:
            return None
        saving = source.landed_cost.total_myr - best.landed_cost.total_myr
        if saving <= 0:
            return None
        deal = Deal(
            title=source.listing.title,
            image_url=best.listing.image_url or source.listing.image_url,
            source_platform=source.listing.platform,
            source_total_myr=source.landed_cost.total_myr,
            best_platform=best.listing.platform,
            best_title=best.listing.title,
            best_url=best.listing.product_url,
            best_total_myr=best.landed_cost.total_myr,
            saving_myr=saving,
            saving_percent=round(float(saving / source.landed_cost.total_myr) * 100, 1),
            found_at=job.completed_at or datetime.now(UTC),
        )
        with self._lock:
            # one entry per source product: the latest comparison replaces an older one
            self._deals = [d for d in self._deals if d.title != deal.title]
            self._deals.insert(0, deal)
            self._prune()
            if self._cache is not None:
                self._cache.set(KEY, [d.model_dump(mode="json") for d in self._deals])
        return deal

    def recent(self, limit: int = 12) -> list[Deal]:
        with self._lock:
            self._prune()
            return self._deals[:limit]

    def _prune(self) -> None:
        cutoff = datetime.now(UTC) - self._keep
        self._deals = [d for d in self._deals if d.found_at >= cutoff][: self._max]

"""Wires the services together; tests build their own container with fake adapters."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import diskcache

from app.adapters.aliexpress import AliExpressAdapter
from app.adapters.base import PlatformAdapter
from app.adapters.browser import BrowserPool
from app.adapters.cache import CachedAdapter, open_cache
from app.adapters.demo import demo_adapters
from app.adapters.lazada import LazadaAdapter
from app.adapters.shopee import ShopeeAdapter
from app.adapters.taobao import TaobaoAdapter
from app.config import Settings
from app.cost.fx import FxService
from app.cost.landed import LandedCostEngine
from app.cost.shipping import ShippingRules
from app.matching.scorer import BasicMatcher, Matcher
from app.schemas import Platform
from app.services.comparison import ComparisonService
from app.services.deals import DealLog
from app.services.jobs import JobStore

log = logging.getLogger(__name__)


@dataclass
class Services:
    settings: Settings
    jobs: JobStore
    comparison: ComparisonService
    browser: BrowserPool | None = None
    cache: diskcache.Cache | None = field(default=None, repr=False)
    visual_index: Any = None
    warm_up: Callable[[], None] | None = None  # loads the ML models; run in a thread at startup
    deals: DealLog = field(default_factory=DealLog)

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()
        if self.cache:
            self.cache.close()
        if self.visual_index is not None:
            self.visual_index.save()


def live_adapters(settings: Settings, browser: BrowserPool, cache: diskcache.Cache) -> dict[Platform, PlatformAdapter]:
    """Public-page connectors, each behind the one-hour listing cache.

    Shopee and Taobao need a logged-in session, so they're only enabled when the backend is attached to the
    Chrome started by scripts/start_chrome.py (PRICEE_BROWSER_CDP_URL).
    """
    connectors: list[PlatformAdapter] = [LazadaAdapter(browser), AliExpressAdapter(browser)]
    if settings.browser_cdp_url:
        connectors += [ShopeeAdapter(browser), TaobaoAdapter(browser)]
    return {a.platform: CachedAdapter(a, cache, settings.listing_cache_ttl_seconds) for a in connectors}


def build_ml(settings: Settings) -> tuple[Matcher, Any, Any, Callable[[], None]] | None:
    """CLIP + MiniLM matcher, visual search and FAISS index, or None when the ML packages aren't installed."""
    if settings.matcher == "basic":
        return None
    try:
        from app.extraction.translate import Translator
        from app.matching.embeddings import Encoders
        from app.matching.images import ImageVectors
        from app.matching.ml_matcher import MlMatcher
        from app.visual.google_vision import GoogleVisionIdentifier
        from app.visual.index import VisualIndex
        from app.visual.search import VisualSearch
    except ImportError:
        if settings.matcher == "ml":
            raise
        log.warning("ML packages not installed (pip install -e .[ml]); using lexical matching, no image search")
        return None
    encoders = Encoders(settings.text_model, settings.image_model)
    translator = Translator(settings.translation_model)
    images = ImageVectors(encoders)
    index = VisualIndex(settings.data_dir / "visual-index")
    matcher = MlMatcher(settings, encoders, images, translator, index)
    identifier = (GoogleVisionIdentifier(settings.google_vision_api_key, settings.google_vision_timeout_seconds)
                  if settings.google_vision_api_key else None)
    visual = VisualSearch(settings, encoders, images, index, translator, identifier=identifier)

    def warm_up() -> None:
        encoders.warm_up()
        translator.warm_up()

    return matcher, visual, index, warm_up


def build_services(
    settings: Settings,
    adapters: dict[Platform, PlatformAdapter] | None = None,
    fx: FxService | None = None,
) -> Services:
    browser = cache = None
    if adapters is None:
        if settings.demo_mode:
            adapters = demo_adapters()
        else:
            browser = BrowserPool(settings.browser_profile_dir, settings.browser_headless,
                                  settings.browser_max_pages, settings.browser_channel, settings.browser_cdp_url)
            cache = open_cache(settings.data_dir)
            adapters = live_adapters(settings, browser, cache)
    fx = fx or FxService(settings.fx_api_url, settings.fx_cache_ttl_seconds)
    cost_engine = LandedCostEngine(fx, ShippingRules.load(), settings.sst_rate)

    matcher: Matcher = BasicMatcher(settings)
    visual = index = warm_up = None
    if (ml := build_ml(settings)) is not None:
        matcher, visual, index, warm_up = ml

    deals = DealLog(cache)  # persisted with the listing cache when there is one
    comparison = ComparisonService(adapters, matcher, cost_engine, settings, visual, deals)
    return Services(settings=settings, jobs=JobStore(), comparison=comparison, browser=browser, cache=cache,
                    visual_index=index, warm_up=warm_up, deals=deals)

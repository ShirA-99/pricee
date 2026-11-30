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
from app.adapters.governor import GovernedAdapter, PlatformGovernor, Politeness
from app.adapters.lazada import LazadaAdapter
from app.adapters.shopee import ShopeeAdapter
from app.adapters.taobao import TaobaoAdapter
from app.adapters.tiktok import TikTokAdapter
from app.ai import Enricher
from app.config import Settings
from app.cost.fx import FxService
from app.cost.landed import LandedCostEngine
from app.cost.shipping import ShippingRules
from app.matching.scorer import BasicMatcher, Matcher
from app.schemas import Platform
from app.services.checks import CheckWatcher
from app.services.comparison import ComparisonService
from app.services.deals import DealLog
from app.services.jobs import JobStore
from app.services.popular import PopularLog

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
    popular: PopularLog = field(default_factory=PopularLog)
    checks: CheckWatcher | None = None  # resumes marketplaces once a verification check is solved

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()
        if self.cache:
            self.cache.close()
        if self.visual_index is not None:
            self.visual_index.save()


def politeness(settings: Settings, platform: Platform) -> Politeness:
    return Politeness(
        min_gap_seconds=settings.politeness_gap_seconds.get(platform.value, 2.0),
        gap_jitter=settings.politeness_gap_jitter,
        hourly_budget=settings.hourly_request_budget,
        max_wait_seconds=settings.politeness_max_wait_seconds,
        cooldown_base_seconds=settings.check_cooldown_seconds,
        cooldown_max_seconds=settings.check_cooldown_max_seconds,
    )


def live_adapters(settings: Settings, browser: BrowserPool, cache: diskcache.Cache
                  ) -> tuple[dict[Platform, PlatformAdapter], dict[Platform, GovernedAdapter]]:
    """Public-page connectors: cache (fresh 1 h, fallback 24 h) → governor (politeness, checks) → connector.

    Shopee, Taobao and TikTok Shop need a logged-in session, so they're only enabled when the backend is attached to the
    Chrome started by scripts/start_chrome.py (PRICEE_BROWSER_CDP_URL).
    """
    connectors: list[PlatformAdapter] = [LazadaAdapter(browser), AliExpressAdapter(browser)]
    if settings.browser_cdp_url:
        connectors += [ShopeeAdapter(browser), TaobaoAdapter(browser), TikTokAdapter(browser)]
    governed = {a.platform: GovernedAdapter(a, PlatformGovernor(a.platform, politeness(settings, a.platform)))
                for a in connectors}
    deadline = max(settings.adapter_timeout_seconds - 3, 5)  # leave time to fall back to saved results
    cached: dict[Platform, PlatformAdapter] = {
        p: CachedAdapter(g, cache, settings.listing_cache_ttl_seconds, settings.stale_cache_seconds, deadline)
        for p, g in governed.items()
    }
    return cached, governed


def build_ml(settings: Settings) -> tuple[Matcher, Any, Any, Callable[[], None]] | None:
    """CLIP + MiniLM matcher, visual search and FAISS index, or None when the ML packages aren't installed."""
    if settings.matcher == "basic":
        return None
    try:
        from app.extraction.translate import Translator
        from app.matching.embeddings import Encoders
        from app.matching.images import ImageVectors
        from app.matching.ml_matcher import MlMatcher
        from app.visual.google_vision import GoogleVisionIdentifier, MonthlyQuota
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
    identifier = (GoogleVisionIdentifier(
        settings.google_vision_api_key, settings.google_vision_timeout_seconds,
        quota=MonthlyQuota(settings.data_dir / "google-vision-usage.json", settings.google_vision_monthly_limit),
    ) if settings.google_vision_api_key else None)
    visual = VisualSearch(settings, encoders, images, index, translator, identifier=identifier)

    def warm_up() -> None:
        encoders.warm_up()
        translator.warm_up()

    return matcher, visual, index, warm_up


def build_enricher(settings: Settings, ml_available: bool) -> tuple[Enricher, Callable[[], object] | None]:
    """Advice and review insights: Claude when a key is set, then the free local model (with the ML extra), then
    rules. Returns the enricher and the local model's loader, which runs in the background at startup."""
    writers: list = []
    load = None
    if settings.anthropic_api_key:
        try:
            from app.ai.writers import ClaudeWriter

            writers.append(ClaudeWriter(settings.anthropic_api_key, settings.ai_model))
        except ImportError:
            log.warning("PRICEE_ANTHROPIC_API_KEY is set but the anthropic package isn't installed "
                        "(pip install -e .[ai])")
    if ml_available and settings.local_llm_model:
        from app.ai.writers import LocalWriter

        local = LocalWriter(settings.local_llm_model)
        writers.append(local)
        load = local.load
    return Enricher(writers, settings.ai_writer_timeout_seconds), load


def _chain(first: Callable[[], None] | None, second: Callable[[], object]) -> Callable[[], None]:
    def run() -> None:
        if first:
            first()
        second()
    return run


def build_services(
    settings: Settings,
    adapters: dict[Platform, PlatformAdapter] | None = None,
    fx: FxService | None = None,
) -> Services:
    browser = cache = None
    governed: dict[Platform, GovernedAdapter] = {}
    if adapters is None:
        if settings.demo_mode:
            adapters = demo_adapters()
        else:
            browser = BrowserPool(settings.browser_profile_dir, settings.browser_headless,
                                  settings.browser_max_pages, settings.browser_channel, settings.browser_cdp_url,
                                  settings.browser_stealth)
            cache = open_cache(settings.data_dir)
            adapters, governed = live_adapters(settings, browser, cache)
    checks = CheckWatcher(governed, browser, settings.check_watch_interval_seconds,
                          tab_idle_seconds=settings.browser_tab_idle_seconds) if governed else None
    fx = fx or FxService(settings.fx_api_url, settings.fx_cache_ttl_seconds)
    cost_engine = LandedCostEngine(fx, ShippingRules.load(), settings.sst_rate)

    matcher: Matcher = BasicMatcher(settings)
    visual = index = warm_up = None
    if (ml := build_ml(settings)) is not None:
        matcher, visual, index, warm_up = ml

    enricher, load_writer = build_enricher(settings, ml_available=ml is not None)
    if load_writer is not None:
        warm_up = _chain(warm_up, load_writer)

    deals = DealLog(cache)  # persisted with the listing cache when there is one
    popular = PopularLog(cache)
    governors = {p: g.governor for p, g in governed.items()}
    comparison = ComparisonService(adapters, matcher, cost_engine, settings, visual, deals, governors, enricher,
                                   popular)
    return Services(settings=settings, jobs=JobStore(), comparison=comparison, browser=browser, cache=cache,
                    visual_index=index, warm_up=warm_up, deals=deals, checks=checks, popular=popular)

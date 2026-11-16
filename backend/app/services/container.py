"""Wires the services together; tests build their own container with fake adapters."""

from dataclasses import dataclass, field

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
from app.matching.scorer import BasicMatcher
from app.schemas import Platform
from app.services.comparison import ComparisonService
from app.services.jobs import JobStore


@dataclass
class Services:
    settings: Settings
    jobs: JobStore
    comparison: ComparisonService
    browser: BrowserPool | None = None
    cache: diskcache.Cache | None = field(default=None, repr=False)

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()
        if self.cache:
            self.cache.close()


def live_adapters(settings: Settings, browser: BrowserPool, cache: diskcache.Cache) -> dict[Platform, PlatformAdapter]:
    """Public-page connectors, each behind the one-hour listing cache.

    Shopee and Taobao need a logged-in session, so they're only enabled when the backend is attached to the
    Chrome started by scripts/start_chrome.py (PRICEE_BROWSER_CDP_URL).
    """
    connectors: list[PlatformAdapter] = [LazadaAdapter(browser), AliExpressAdapter(browser)]
    if settings.browser_cdp_url:
        connectors += [ShopeeAdapter(browser), TaobaoAdapter(browser)]
    return {a.platform: CachedAdapter(a, cache, settings.listing_cache_ttl_seconds) for a in connectors}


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
    matcher = BasicMatcher(settings.match_weights, settings.match_threshold)
    comparison = ComparisonService(adapters, matcher, cost_engine, settings)
    return Services(settings=settings, jobs=JobStore(), comparison=comparison, browser=browser, cache=cache)

"""Wires the services together; tests build their own container with fake adapters."""

from dataclasses import dataclass

from app.adapters.base import PlatformAdapter
from app.adapters.demo import demo_adapters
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


def build_services(
    settings: Settings,
    adapters: dict[Platform, PlatformAdapter] | None = None,
    fx: FxService | None = None,
) -> Services:
    if adapters is None and settings.demo_mode:
        adapters = demo_adapters()
    fx = fx or FxService(settings.fx_api_url, settings.fx_cache_ttl_seconds)
    cost_engine = LandedCostEngine(fx, ShippingRules.load(), settings.sst_rate)
    matcher = BasicMatcher(settings.match_weights, settings.match_threshold)
    comparison = ComparisonService(adapters or {}, matcher, cost_engine, settings)
    return Services(settings=settings, jobs=JobStore(), comparison=comparison)

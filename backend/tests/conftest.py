import asyncio
from decimal import Decimal

import httpx
import pytest

from app.adapters.base import PlatformAdapter, SearchQuery
from app.config import Settings
from app.cost.fx import FxService
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Currency, Platform, ProductListing

FX_PAYLOAD = {
    "result": "success",
    "base_code": "MYR",
    "time_last_update_unix": 1763251201,
    "rates": {"MYR": 1, "CNY": 1.534, "USD": 0.2128},
}


def fx_client(payload: dict | None = None, fail: bool = False) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            return httpx.Response(503)
        return httpx.Response(200, json=payload or FX_PAYLOAD)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.fixture
def fx() -> FxService:
    return FxService("https://fx.test/latest/MYR", ttl_seconds=3600, client=fx_client())


@pytest.fixture(autouse=True)
def _no_real_keys(monkeypatch) -> None:
    """Environment variables beat backend/.env: no test may use the developer's Google or access key."""
    monkeypatch.setenv("PRICEE_GOOGLE_VISION_API_KEY", "")
    monkeypatch.setenv("PRICEE_ACCESS_KEY", "")


@pytest.fixture
def settings() -> Settings:
    # No Google key and no access key in tests, whatever the developer's backend/.env holds.
    return Settings(adapter_timeout_seconds=0.5, source_timeout_seconds=0.5, matcher="basic",
                    google_vision_api_key="", access_key="")


def listing(platform: Platform, product_id: str, title: str, price: str, **kwargs) -> ProductListing:
    return ProductListing(
        platform=platform,
        product_id=product_id,
        title=title,
        price=Decimal(price),
        product_url=kwargs.pop("product_url", f"https://{platform.value}.test/item/{product_id}"),
        currency=kwargs.pop("currency", Currency.MYR),
        **kwargs,
    )


class FakeAdapter(PlatformAdapter):
    """Returns canned listings, optionally after a delay or by raising."""

    def __init__(self, platform: Platform, results: list[ProductListing] | None = None, *,
                 delay: float = 0, error: Exception | None = None,
                 source: ProductListing | None = None) -> None:
        self.platform = platform  # type: ignore[misc]
        self.results = results or []
        self.delay = delay
        self.error = error
        self.source = source
        self.queries: list[SearchQuery] = []

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        self.queries.append(query)
        await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.results

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        if self.source is None:
            raise NotImplementedError
        return self.source

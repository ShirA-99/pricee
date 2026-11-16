from decimal import Decimal

import pytest

from app.cost.fx import FxService, FxUnavailable
from app.schemas import Currency
from tests.conftest import fx_client


async def test_rates_are_inverted_to_myr(fx: FxService) -> None:
    cny = await fx.to_myr(Currency.CNY)
    usd = await fx.to_myr(Currency.USD)
    assert cny.rate == Decimal("0.651890")
    assert usd.rate == Decimal("4.699248")
    assert cny.retrieved_at.year == 2025 and not cny.is_stale


async def test_myr_is_identity(fx: FxService) -> None:
    assert (await fx.to_myr(Currency.MYR)).rate == Decimal(1)


async def test_unavailable_without_any_rates() -> None:
    service = FxService("https://fx.test", ttl_seconds=3600, client=fx_client(fail=True))
    with pytest.raises(FxUnavailable):
        await service.to_myr(Currency.CNY)


async def test_serves_stale_rate_when_refresh_fails(fx: FxService) -> None:
    await fx.to_myr(Currency.CNY)
    fx._client = fx_client(fail=True)
    fx._expires_at = 0  # force the cache to expire
    rate = await fx.to_myr(Currency.CNY)
    assert rate.is_stale and rate.rate == Decimal("0.651890")

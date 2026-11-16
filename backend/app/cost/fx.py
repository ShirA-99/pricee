"""Live CNY/USD → MYR conversion via ExchangeRate-API's open endpoint, cached with a timestamp."""

import asyncio
import time
from datetime import UTC, datetime
from decimal import Decimal

import httpx

from app.schemas import Currency, CurrencyRate

RATE_PLACES = Decimal("0.000001")


class FxUnavailable(RuntimeError):
    pass


class FxService:
    def __init__(self, api_url: str, ttl_seconds: int, client: httpx.AsyncClient | None = None) -> None:
        self._api_url = api_url
        self._ttl = ttl_seconds
        self._client = client
        self._rates: dict[Currency, CurrencyRate] = {}
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def to_myr(self, currency: Currency) -> CurrencyRate:
        if currency == Currency.MYR:
            return CurrencyRate(from_currency=Currency.MYR, rate=Decimal(1), retrieved_at=datetime.now(UTC))
        async with self._lock:
            if time.monotonic() >= self._expires_at or currency not in self._rates:
                await self._refresh()
        if currency not in self._rates:
            raise FxUnavailable(f"No exchange rate available for {currency}.")
        return self._rates[currency]

    async def _refresh(self) -> None:
        try:
            client = self._client or httpx.AsyncClient(timeout=10)
            try:
                response = await client.get(self._api_url)
                response.raise_for_status()
                payload = response.json()
            finally:
                if self._client is None:
                    await client.aclose()
            if payload.get("result") != "success":
                raise FxUnavailable(f"Exchange-rate API error: {payload.get('error-type', 'unknown')}")
        except (httpx.HTTPError, ValueError, FxUnavailable):
            # Keep serving the previous rates, flagged as stale, rather than failing the comparison.
            self._rates = {c: r.model_copy(update={"is_stale": True}) for c, r in self._rates.items()}
            self._expires_at = time.monotonic() + self._ttl
            return

        # The endpoint is based on MYR, so rates are "foreign units per 1 MYR"; invert for foreign → MYR.
        updated = datetime.fromtimestamp(payload["time_last_update_unix"], UTC)
        rates = payload["rates"]
        self._rates = {
            currency: CurrencyRate(
                from_currency=currency,
                rate=(Decimal(1) / Decimal(str(rates[currency.value]))).quantize(RATE_PLACES),
                retrieved_at=updated,
            )
            for currency in Currency
            if currency != Currency.MYR and currency.value in rates
        }
        self._expires_at = time.monotonic() + self._ttl

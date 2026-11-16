"""NFR Scalability: at least 20 concurrent comparisons, each keeping its own results."""

import asyncio
import random
from decimal import Decimal

import httpx

from app.adapters.base import PlatformAdapter, SearchQuery
from app.extraction.url_parser import ParsedSourceUrl
from app.main import create_app
from app.schemas import Platform, ProductListing
from app.services.container import build_services
from tests.conftest import listing

SESSIONS = 20


class EchoAdapter(PlatformAdapter):
    """Returns a listing named after the query, after a random delay, so sessions interleave."""

    def __init__(self, platform: Platform) -> None:
        self.platform = platform  # type: ignore[misc]

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        await asyncio.sleep(random.uniform(0.01, 0.2))
        tag = query.text.split()[-1]
        return [listing(self.platform, f"{self.platform}-{tag}", f"product {tag}", "10.00",
                        shipping_fee=Decimal("1.00"))]

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        await asyncio.sleep(random.uniform(0.01, 0.1))
        return listing(self.platform, source.product_id, f"product item{source.product_id}", "12.00",
                       shipping_fee=Decimal("1.00"))


async def test_twenty_concurrent_sessions_keep_their_own_results(settings, fx) -> None:
    adapters = {p: EchoAdapter(p) for p in (Platform.SHOPEE, Platform.LAZADA, Platform.ALIEXPRESS)}
    services = build_services(settings, adapters=adapters, fx=fx)
    transport = httpx.ASGITransport(app=create_app(services))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        async def session(n: int) -> tuple[int, dict]:
            created = await client.post("/api/compare/link", json={"url": f"https://shopee.com.my/product/1/{n}"})
            job_id = created.json()["job_id"]
            while True:
                job = (await client.get(f"/api/compare/{job_id}")).json()
                if job["state"] in ("completed", "failed"):
                    return n, job
                await asyncio.sleep(0.02)

        results = await asyncio.gather(*(session(n) for n in range(1000, 1000 + SESSIONS)))

    for n, job in results:
        assert job["state"] == "completed"
        titles = {r["listing"]["title"] for r in job["results"]}
        assert titles == {f"product item{n}"}, f"session {n} got someone else's results: {titles}"
        assert len(job["results"]) == 4  # its own source + one search hit from each of the three platforms

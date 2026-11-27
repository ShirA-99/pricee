import asyncio
from decimal import Decimal

import httpx
import pytest

from app.main import create_app
from app.schemas import Platform
from app.services.container import build_services
from tests.conftest import FakeAdapter, listing

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture
def client(settings, fx):
    source = listing(Platform.SHOPEE, "100", "Anker PowerCore 10000mAh", "99.00",
                     shipping_fee=Decimal("4.90"))
    services = build_services(settings, adapters={Platform.SHOPEE: FakeAdapter(Platform.SHOPEE, source=source)},
                              fx=fx)
    transport = httpx.ASGITransport(app=create_app(services))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_health(client) -> None:
    health = (await client.get("/api/health")).json()
    assert health["status"] == "ok" and health["demo_mode"] is False
    assert health["image_search"] is False and health["photo_identifier"] == "local"
    assert set(health["platforms"]) == {"shopee", "lazada", "taobao", "aliexpress", "tiktok"}
    assert health["platforms"]["shopee"]["connected"] and not health["platforms"]["lazada"]["connected"]


async def test_storefront_endpoints_without_an_index(client) -> None:
    assert (await client.get("/api/featured?category=electronics")).json() == []
    assert (await client.get("/api/deals")).json() == []
    response = await client.post("/api/compare/product", json={"platform": "aliexpress", "product_id": "1"})
    assert response.status_code == 404


async def test_link_comparison_round_trip(client) -> None:
    created = await client.post("/api/compare/link", json={"url": "https://shopee.com.my/product/1/100"})
    assert created.status_code == 202
    job_id = created.json()["job_id"]

    for _ in range(50):
        job = (await client.get(f"/api/compare/{job_id}")).json()
        if job["state"] in ("completed", "failed"):
            break
        await asyncio.sleep(0.02)

    assert job["state"] == "completed"
    best = job["results"][0]
    assert best["is_source"] and best["landed_cost"]["total_myr"] == "111.82"  # 99 + 7.92 SST + 4.90
    assert job["platforms"]["shopee"]["state"] == "done"


async def test_invalid_link_returns_explanation(client) -> None:
    response = await client.post("/api/compare/link", json={"url": "https://www.amazon.com/dp/B0"})
    assert response.status_code == 400
    assert "Only Shopee" in response.json()["detail"]


async def test_unknown_job(client) -> None:
    assert (await client.get("/api/compare/nope")).status_code == 404


async def test_image_validation(client, settings) -> None:
    too_big = b"\xff\xd8\xff" + b"\x00" * settings.max_image_bytes
    assert (await client.post("/api/compare/image", files={"file": ("a.jpg", too_big)})).status_code == 413
    gif = b"GIF89a" + b"\x00" * 16
    assert (await client.post("/api/compare/image", files={"file": ("a.gif", gif)})).status_code == 415
    assert (await client.post("/api/compare/image", files={"file": ("a.png", PNG)})).status_code == 501

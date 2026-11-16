import httpx
import pytest

from app.main import create_app
from app.services.container import build_services

KEY = "s3cret-key"


def make_client(settings, fx, key: str, host: str) -> httpx.AsyncClient:
    app = create_app(build_services(settings, adapters={}, fx=fx), access_key=key)
    transport = httpx.ASGITransport(app=app, client=(host, 50000))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.parametrize("host", ["127.0.0.1", "192.168.0.30"])
async def test_no_key_configured_allows_everyone(settings, fx, host) -> None:
    async with make_client(settings, fx, "", host) as client:
        assert (await client.get("/api/health")).status_code == 200


async def test_direct_local_requests_need_no_key(settings, fx) -> None:
    async with make_client(settings, fx, KEY, "127.0.0.1") as client:
        assert (await client.get("/api/health")).status_code == 200


async def test_tunnel_requests_need_the_key(settings, fx) -> None:
    # cloudflared connects from 127.0.0.1 but Cloudflare adds CF-Connecting-IP to every request
    tunnel = {"CF-Connecting-IP": "203.0.113.9"}
    async with make_client(settings, fx, KEY, "127.0.0.1") as client:
        denied = await client.get("/api/health", headers=tunnel)
        assert denied.status_code == 401 and "access key" in denied.json()["detail"]
        wrong = await client.get("/api/health", headers={**tunnel, "X-Pricee-Key": "nope"})
        assert wrong.status_code == 401
        ok = await client.get("/api/health", headers={**tunnel, "X-Pricee-Key": KEY})
        assert ok.status_code == 200


async def test_other_devices_need_the_key(settings, fx) -> None:
    async with make_client(settings, fx, KEY, "192.168.0.30") as client:
        assert (await client.get("/api/featured")).status_code == 401
        assert (await client.get("/api/featured", headers={"X-Pricee-Key": KEY})).status_code == 200


async def test_preflight_and_non_api_paths_are_not_blocked(settings, fx) -> None:
    async with make_client(settings, fx, KEY, "192.168.0.30") as client:
        preflight = await client.options("/api/health", headers={
            "Origin": "http://localhost:8081", "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-pricee-key"})
        assert preflight.status_code == 200
        assert (await client.get("/docs")).status_code == 200

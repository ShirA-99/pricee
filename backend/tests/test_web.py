import httpx
import pytest

from app.main import create_app
from app.services.container import build_services

KEY = "s3cret-key"


@pytest.fixture
def dist(tmp_path):
    root = tmp_path / "dist"
    (root / "_expo" / "static" / "js").mkdir(parents=True)
    (root / "index.html").write_text("<html>pricee app</html>", encoding="utf-8")
    (root / "_expo" / "static" / "js" / "entry-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (root / "favicon.ico").write_bytes(b"ico")
    (tmp_path / "secret.txt").write_text("outside", encoding="utf-8")
    return root


def make_client(settings, fx, web_dir, host="203.0.113.9") -> httpx.AsyncClient:
    app = create_app(build_services(settings, adapters={}, fx=fx), access_key=KEY, web_dir=web_dir)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(host, 50000)), base_url="http://test")


async def test_serves_the_app_without_a_key(settings, fx, dist) -> None:
    async with make_client(settings, fx, dist) as client:
        home = await client.get("/")
        assert home.status_code == 200 and "pricee app" in home.text
        assert home.headers["cache-control"] == "no-cache"
        asset = await client.get("/_expo/static/js/entry-abc123.js")
        assert asset.status_code == 200 and "immutable" in asset.headers["cache-control"]
        assert (await client.get("/favicon.ico")).content == b"ico"


async def test_app_routes_fall_back_to_index(settings, fx, dist) -> None:
    async with make_client(settings, fx, dist) as client:
        for path in ("/settings", "/results/abc123", "/recent"):
            response = await client.get(path)
            assert response.status_code == 200 and "pricee app" in response.text


async def test_api_keeps_the_key_check_and_unknown_api_paths_404(settings, fx, dist) -> None:
    async with make_client(settings, fx, dist) as client:
        assert (await client.get("/api/health")).status_code == 401
        assert (await client.get("/api/health", headers={"X-Pricee-Key": KEY})).status_code == 200
        assert (await client.get("/api/nope", headers={"X-Pricee-Key": KEY})).status_code == 404


async def test_files_outside_the_export_are_never_served(settings, fx, dist) -> None:
    async with make_client(settings, fx, dist) as client:
        response = await client.get("/../secret.txt")
        assert "outside" not in response.text
        response = await client.get("/%2e%2e/secret.txt")
        assert "outside" not in response.text


async def test_no_export_means_no_web_routes(settings, fx, tmp_path) -> None:
    async with make_client(settings, fx, tmp_path / "missing") as client:
        assert (await client.get("/")).status_code == 404


async def test_an_export_built_after_startup_is_served(settings, fx, tmp_path) -> None:
    late = tmp_path / "late"
    async with make_client(settings, fx, late) as client:
        assert (await client.get("/")).status_code == 404  # not built yet
        late.mkdir()
        (late / "index.html").write_text("<html>built later</html>", encoding="utf-8")
        assert "built later" in (await client.get("/settings")).text

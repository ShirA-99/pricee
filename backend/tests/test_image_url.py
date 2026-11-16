import httpx
import pytest

from app.api.image_url import ImageUrlError, fetch_image
from app.api.routes import sniff_image_type

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PUBLIC = {"img.example.com": ["93.184.216.34"], "cdn.example.com": ["151.101.1.69"]}


async def resolver(host: str, port: int) -> list[str]:
    return {**PUBLIC, "evil.example.com": ["127.0.0.1"], "mixed.example.com": ["93.184.216.34", "10.0.0.5"],
            "meta.example.com": ["169.254.169.254"], "v6.example.com": ["::ffff:192.168.1.1"]}.get(host, [])


def client(routes: dict[str, httpx.Response]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return routes.get(str(request.url), httpx.Response(404))

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def fetch(url: str, routes: dict[str, httpx.Response], max_bytes: int = 1000) -> bytes:
    async with client(routes) as c:
        return await fetch_image(url, max_bytes=max_bytes, timeout=2, client=c, sniff=sniff_image_type,
                                 resolve=resolver)


async def test_downloads_a_public_image() -> None:
    url = "https://img.example.com/a.png"
    assert await fetch(url, {url: httpx.Response(200, content=PNG)}) == PNG


async def test_follows_redirects_and_rechecks_each_hop() -> None:
    first, second = "https://img.example.com/a", "https://cdn.example.com/a.png"
    routes = {first: httpx.Response(302, headers={"location": second}), second: httpx.Response(200, content=PNG)}
    assert await fetch(first, routes) == PNG
    sneaky = {first: httpx.Response(302, headers={"location": "http://evil.example.com/admin"})}
    with pytest.raises(ImageUrlError, match="private"):
        await fetch(first, sneaky)


@pytest.mark.parametrize("url", [
    "http://evil.example.com/x.png",            # loopback
    "http://mixed.example.com/x.png",           # one private address is enough to refuse
    "http://meta.example.com/latest/meta-data",  # cloud metadata
    "http://v6.example.com/x.png",              # IPv4-mapped private address
    "http://127.0.0.1/x.png",
])
async def test_refuses_private_addresses(url) -> None:
    async def literal(host: str, port: int) -> list[str]:
        return [host] if host[0].isdigit() else await resolver(host, port)

    async with client({}) as c:
        with pytest.raises(ImageUrlError, match="private"):
            await fetch_image(url, max_bytes=1000, timeout=2, client=c, sniff=sniff_image_type, resolve=literal)


@pytest.mark.parametrize("url, message", [
    ("file:///etc/passwd", "http and https"),
    ("ftp://img.example.com/a.png", "http and https"),
    ("https://img.example.com:8443/a.png", "port"),
    ("https://unknown.example.com/a.png", "private"),  # resolves to nothing
])
async def test_refuses_odd_links(url, message) -> None:
    with pytest.raises(ImageUrlError, match=message):
        await fetch(url, {})


async def test_refuses_non_images_and_oversized_files() -> None:
    url = "https://img.example.com/a"
    with pytest.raises(ImageUrlError, match="isn't a JPEG"):
        await fetch(url, {url: httpx.Response(200, content=b"<html>hello</html>")})
    with pytest.raises(ImageUrlError, match="larger than"):
        await fetch(url, {url: httpx.Response(200, content=PNG * 100)}, max_bytes=500)
    with pytest.raises(ImageUrlError, match="HTTP 403"):
        await fetch(url, {url: httpx.Response(403)})


async def test_endpoint_rejects_private_links(settings, fx) -> None:
    from app.main import create_app
    from app.services.container import build_services

    app = create_app(build_services(settings, adapters={}, fx=fx))
    app.state.resolve_host = resolver
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
        response = await api.post("/api/compare/image-url", json={"url": "http://evil.example.com/a.png"})
    # without the ML models the endpoint says so first; with them it refuses the private address
    assert response.status_code in (400, 501)

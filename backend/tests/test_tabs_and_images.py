"""Idle marketplace tabs are closed (except one waiting for a check); the image relay."""

import time

import httpx
import pytest

from app.adapters.browser import BrowserPool
from app.api.images import allowed, thumbnail
from app.main import create_app
from app.services.container import build_services

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class FakePage:
    def __init__(self) -> None:
        self.closed = False

    def is_closed(self) -> bool:
        return self.closed

    async def close(self) -> None:
        self.closed = True


async def test_idle_tabs_close_but_busy_and_check_tabs_stay(tmp_path) -> None:
    pool = BrowserPool(tmp_path, cdp_url="http://127.0.0.1:9222")
    old = time.monotonic() - 600
    pages = {k: FakePage() for k in ("lazada", "shopee", "taobao", "aliexpress")}
    pool._warm.update(pages)  # noqa: SLF001 - unit test of the pool's bookkeeping
    pool._last_used.update({"lazada": old, "shopee": old, "taobao": old, "aliexpress": time.monotonic()})
    pool._busy.add("taobao")

    closed = await pool.close_idle(120, keep={"shopee"})

    assert closed == ["lazada"]
    assert pages["lazada"].closed and not pages["shopee"].closed  # shopee is waiting for a check
    assert not pages["taobao"].closed and not pages["aliexpress"].closed  # in use / used recently
    assert pool.warm_page("lazada") is None and pool.warm_page("shopee") is pages["shopee"]


def test_relay_only_allows_marketplace_image_hosts() -> None:
    assert allowed("https://ae-pic-a1.aliexpress-media.com/kf/S1.jpg")
    assert allowed("https://g-search3.alicdn.com/img/bao/uploaded/i4/x.jpg")
    assert allowed("https://down-my.img.susercontent.com/file/abc")
    assert not allowed("http://ae-pic-a1.aliexpress-media.com/kf/S1.jpg")  # https only
    assert not allowed("https://evil.example.com/x.jpg")
    assert not allowed("https://aliexpress-media.com.evil.example/x.jpg")


def test_alibaba_images_are_fetched_as_thumbnails() -> None:
    assert thumbnail("https://ae-pic-a1.aliexpress-media.com/kf/S1.jpg") == \
        "https://ae-pic-a1.aliexpress-media.com/kf/S1.jpg_350x350.jpg"
    assert thumbnail("https://ae-pic-a1.aliexpress-media.com/kf/S1.jpg_220x220.jpg").endswith("_220x220.jpg")
    assert thumbnail("https://down-my.img.susercontent.com/file/abc") == "https://down-my.img.susercontent.com/file/abc"


@pytest.fixture
def relay(settings, fx, tmp_path, monkeypatch):
    import diskcache

    from app.api import images

    calls = []

    async def fake_fetch(url, **kwargs):
        calls.append(url)
        if "_350x350" in url:
            raise images.ImageUrlError("HTTP 429")
        return PNG

    monkeypatch.setattr(images, "fetch_image", fake_fetch)
    services = build_services(settings, adapters={}, fx=fx)
    services.cache = diskcache.Cache(str(tmp_path / "cache"))
    app = create_app(services, access_key="secret", web_dir=tmp_path / "none")
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("203.0.113.9", 1)),
                               base_url="http://test")
    yield client, calls
    services.cache.close()


async def test_relay_serves_and_caches_without_an_access_key(relay) -> None:
    client, calls = relay
    url = "https://ae-pic-a1.aliexpress-media.com/kf/S1.jpg"
    async with client:
        first = await client.get("/img", params={"u": url})
        assert first.status_code == 200 and first.headers["content-type"] == "image/png"
        assert calls == [url + "_350x350.jpg", url]  # thumbnail refused, so the original was used
        second = await client.get("/img", params={"u": url})
        assert second.content == PNG and len(calls) == 2  # served from the cache
        refused = await client.get("/img", params={"u": "https://evil.example.com/x.png"})
        assert refused.status_code == 400

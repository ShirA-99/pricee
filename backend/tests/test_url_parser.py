import httpx
import pytest

from app.config import Settings
from app.extraction.url_parser import InvalidSourceUrl, parse_source_url, resolve_source_url
from app.schemas import Platform

DOMAINS = Settings().allowed_source_domains


@pytest.mark.parametrize(
    "url",
    [
        "https://shopee.com.my/Apple-AirPods-Pro-2nd-Gen-USB-C-i.123456.987654321",
        "https://shopee.com.my/Apple-AirPods-Pro-2nd-Gen-USB-C-i.123456.987654321?sp_atk=abc&xptdk=def",
        "shopee.com.my/product/123456/987654321",
        "http://m.shopee.com.my/product/123456/987654321",
    ],
)
def test_shopee_links(url: str) -> None:
    parsed = parse_source_url(url, DOMAINS)
    assert parsed.platform == Platform.SHOPEE
    assert (parsed.shop_id, parsed.product_id) == ("123456", "987654321")
    assert parsed.canonical_url == "https://shopee.com.my/product/123456/987654321"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.lazada.com.my/products/apple-airpods-pro-i3456789012-s16789012345.html",
        "https://www.lazada.com.my/products/apple-airpods-pro-i3456789012.html?spm=a2o4k.home",
        "https://www.lazada.com.my/products/pdp-i3456789012.html",
    ],
)
def test_lazada_links(url: str) -> None:
    parsed = parse_source_url(url, DOMAINS)
    assert parsed.platform == Platform.LAZADA
    assert parsed.product_id == "3456789012"


@pytest.mark.parametrize(
    "url, message",
    [
        ("", "Paste"),
        ("https://www.taobao.com/item.htm?id=1", "Only Shopee"),
        ("https://evil-shopee.com.my/product/1/2", "Only Shopee"),
        ("https://shopee.com.my/search?keyword=airpods", "isn't a product page"),
        ("https://www.lazada.com.my/catalog/?q=airpods", "isn't a product page"),
        ("ftp://shopee.com.my/product/1/2", "doesn't look like a web link"),
    ],
)
def test_rejected_links_explain_why(url: str, message: str) -> None:
    with pytest.raises(InvalidSourceUrl, match=message):
        parse_source_url(url, DOMAINS)


async def test_short_link_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "shp.ee":
            return httpx.Response(302, headers={"Location": "https://shopee.com.my/product/11/22"})
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        parsed = await resolve_source_url("https://shp.ee/abc123", DOMAINS, client)
    assert (parsed.shop_id, parsed.product_id) == ("11", "22")

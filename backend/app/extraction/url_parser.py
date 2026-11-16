"""Validate and parse Shopee Malaysia / Lazada Malaysia product links (FR: link input)."""

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.schemas import Platform

SHORT_LINK_HOSTS = {"shp.ee", "s.shopee.com.my", "s.lazada.com.my", "c.lazada.com.my"}

# shopee.com.my/Some-Name-i.<shop>.<item>  |  shopee.com.my/product/<shop>/<item>
_SHOPEE_SLUG = re.compile(r"-i\.(\d+)\.(\d+)")
_SHOPEE_PRODUCT = re.compile(r"^/product/(\d+)/(\d+)")
# lazada.com.my/products/some-name-i<item>(-s<sku>).html
_LAZADA_ITEM = re.compile(r"-i(\d+)(?:-s(\d+))?\.html")


class InvalidSourceUrl(ValueError):
    """Raised with a shopper-facing explanation of why the link cannot be used."""


@dataclass(frozen=True)
class ParsedSourceUrl:
    platform: Platform
    product_id: str
    canonical_url: str
    shop_id: str | None = None
    sku_id: str | None = None
    url: str = ""  # the link as given (resolved), which keeps the shopper's chosen variant


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _split(url: str) -> tuple[str, str]:
    url = url.strip()
    if not url:
        raise InvalidSourceUrl("Paste a Shopee or Lazada product link.")
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise InvalidSourceUrl("That doesn't look like a web link.")
    return parsed.hostname.lower(), parsed.path


def parse_source_url(url: str, allowed_domains: list[str]) -> ParsedSourceUrl:
    """Parse a full (already resolved) product URL."""
    host, path = _split(url)
    full_url = url.strip() if "://" in url else "https://" + url.strip()
    if not any(_host_matches(host, d) for d in allowed_domains):
        raise InvalidSourceUrl(
            "Only Shopee Malaysia (shopee.com.my) and Lazada Malaysia (lazada.com.my) links are supported."
        )

    if _host_matches(host, "shopee.com.my"):
        match = _SHOPEE_PRODUCT.search(path) or _SHOPEE_SLUG.search(path)
        if not match:
            raise InvalidSourceUrl("This Shopee link isn't a product page. Open the product and copy its link.")
        shop_id, item_id = match.groups()
        return ParsedSourceUrl(
            platform=Platform.SHOPEE,
            product_id=item_id,
            shop_id=shop_id,
            canonical_url=f"https://shopee.com.my/product/{shop_id}/{item_id}",
            url=full_url,
        )

    if _host_matches(host, "lazada.com.my"):
        match = _LAZADA_ITEM.search(path)
        if not match:
            raise InvalidSourceUrl("This Lazada link isn't a product page. Open the product and copy its link.")
        item_id, sku_id = match.groups()
        return ParsedSourceUrl(
            platform=Platform.LAZADA,
            product_id=item_id,
            sku_id=sku_id,
            canonical_url=f"https://www.lazada.com.my/products/pdp-i{item_id}.html",
            url=full_url,
        )

    raise InvalidSourceUrl("This link is from a supported domain but isn't a product page.")


async def resolve_source_url(
    url: str, allowed_domains: list[str], client: httpx.AsyncClient | None = None
) -> ParsedSourceUrl:
    """Parse a link, first following redirects when it is an app share short-link (e.g. shp.ee/abc)."""
    host, _ = _split(url)
    if host in SHORT_LINK_HOSTS:
        if "://" not in url:
            url = "https://" + url.strip()
        owns_client = client is None
        client = client or httpx.AsyncClient(timeout=10)
        try:
            response = await client.get(url, follow_redirects=True)
            url = str(response.url)
        except httpx.HTTPError as exc:
            raise InvalidSourceUrl("Couldn't open that short link. Try copying the full product link.") from exc
        finally:
            if owns_client:
                await client.aclose()
    return parse_source_url(url, allowed_domains)

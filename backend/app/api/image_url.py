"""Download an image the shopper dropped as a link (e.g. dragged from another website), safely.

The backend fetches a URL chosen by a visitor, so it guards against server-side request forgery:
- http/https only, standard ports;
- every host (including each redirect hop, followed by hand, at most 3) must resolve only to public IP
  addresses: loopback, private, link-local, reserved and similar ranges are refused, so a link can't
  reach this PC's own services, the router or cloud metadata endpoints;
- the body must be a JPEG, PNG or WebP (checked from its bytes) of at most the upload limit, read in
  chunks so a huge file is cut off early; the whole download is time-limited.
"""

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from urllib.parse import urljoin, urlsplit

import httpx

Resolver = Callable[[str, int], Awaitable[list[str]]]
MAX_REDIRECTS = 3


class ImageUrlError(ValueError):
    """A shopper-facing reason the link couldn't be used."""


async def resolve_host(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return sorted({info[4][0] for info in infos})


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


async def _check_target(url: str, resolve: Resolver) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ImageUrlError("Only http and https image links can be used.")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if port not in (80, 443):
        raise ImageUrlError("That image link uses an unusual port, so it can't be fetched.")
    try:
        addresses = await resolve(parts.hostname, port)
    except OSError as exc:
        raise ImageUrlError("That image link's website couldn't be found.") from exc
    if not addresses or not all(_is_public(a) for a in addresses):
        raise ImageUrlError("That image link points to a private address, so it can't be fetched.")


async def fetch_image(url: str, *, max_bytes: int, timeout: float, client: httpx.AsyncClient,
                      sniff: Callable[[bytes], str | None], resolve: Resolver = resolve_host) -> bytes:
    """The image bytes behind `url`, or ImageUrlError with a reason the shopper can act on."""
    try:
        async with asyncio.timeout(timeout):
            for _ in range(MAX_REDIRECTS + 1):
                await _check_target(url, resolve)
                async with client.stream("GET", url, follow_redirects=False,
                                         # no AVIF: image CDNs serve it when offered, and it can't be read here
                                         headers={"Accept": "image/webp,image/jpeg,image/png;q=0.9"}) as response:
                    if response.is_redirect and (location := response.headers.get("location")):
                        url = urljoin(url, location)
                        continue
                    if response.status_code != 200:
                        raise ImageUrlError(f"That image link didn't work (HTTP {response.status_code}).")
                    declared = int(response.headers.get("content-length") or 0)
                    if declared > max_bytes:
                        raise ImageUrlError(_too_big(max_bytes))
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        data += chunk
                        if len(data) > max_bytes:
                            raise ImageUrlError(_too_big(max_bytes))
                if sniff(bytes(data[:16])) is None:
                    raise ImageUrlError("That link isn't a JPEG, PNG or WebP image.")
                return bytes(data)
            raise ImageUrlError("That image link redirects too many times.")
    except TimeoutError as exc:
        raise ImageUrlError("That image took too long to download.") from exc
    except httpx.HTTPError as exc:
        raise ImageUrlError("That image couldn't be downloaded.") from exc


def _too_big(limit: int) -> str:
    return f"That image is larger than {limit // (1024 * 1024)} MB."

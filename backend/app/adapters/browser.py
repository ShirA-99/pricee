"""Shared browser for the public-page connectors.

Two modes:
- attach (PRICEE_BROWSER_CDP_URL set): connect to a normal Google Chrome started by
  scripts/start_chrome.py. Chrome runs without automation switches, so the shopper-style logins done by
  hand in that window (Shopee, Taobao) work and are reused. Pricee only opens and closes its own tabs.
- launch (default): start Chrome/Chromium through Playwright with a persistent profile. Enough for
  Lazada and AliExpress, which don't need a login.

Pages are opened per request under a concurrency limit, and images, fonts and media are not downloaded.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, Playwright, Route, async_playwright

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/141.0.0.0 Safari/537.36"
)

# Region and currency so marketplaces show what a shopper in Malaysia sees.
REGION_COOKIES = [
    {"name": "aep_usuc_f", "value": "site=glo&c_tp=MYR&region=MY&b_locale=en_US",
     "domain": ".aliexpress.com", "path": "/"},
]

_BLOCKED_RESOURCES = {"image", "media", "font"}


class BrowserUnavailable(RuntimeError):
    pass


class BrowserPool:
    def __init__(self, profile_dir: Path, headless: bool = True, max_pages: int = 6, channel: str = "",
                 cdp_url: str = "") -> None:
        self._profile_dir = profile_dir
        self._headless = headless
        self._channel = channel or None
        self._cdp_url = cdp_url
        self._pages = asyncio.Semaphore(max_pages)
        self._lock = asyncio.Lock()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def _ensure_started(self) -> BrowserContext:
        async with self._lock:
            if self._context is not None and (self._browser is None or self._browser.is_connected()):
                return self._context
            self._playwright = self._playwright or await async_playwright().start()
            if self._cdp_url:
                try:
                    self._browser = await self._playwright.chromium.connect_over_cdp(self._cdp_url)
                except Exception as exc:
                    raise BrowserUnavailable(
                        f"Chrome isn't reachable at {self._cdp_url}. Start it with scripts/start_chrome.py."
                    ) from exc
                self._context = self._browser.contexts[0]
            else:
                self._context = await launch_profile(self._playwright, self._profile_dir, self._headless,
                                                     self._channel)
            await self._context.add_cookies(REGION_COOKIES)
            return self._context

    @asynccontextmanager
    async def page(self, block_resources: bool = True) -> AsyncIterator[Page]:
        context = await self._ensure_started()
        async with self._pages:
            page = await context.new_page()
            if block_resources:
                await page.route("**/*", _block_heavy)
            try:
                yield page
            finally:
                await page.close()

    async def close(self) -> None:
        async with self._lock:
            if self._browser is not None:
                # Attached mode: disconnect only; the user's Chrome window stays open.
                await self._browser.close()
                self._browser = None
            elif self._context is not None:
                await self._context.close()
            self._context = None
            if self._playwright is not None:
                await self._playwright.stop()
                self._playwright = None


async def launch_profile(playwright: Playwright, profile_dir: Path, headless: bool,
                         channel: str | None) -> BrowserContext:
    """Persistent profile for launch mode."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    return await playwright.chromium.launch_persistent_context(
        str(profile_dir),
        channel=channel,
        headless=headless,
        # Installed Chrome reports its own, current user agent; only the bundled build needs one set.
        user_agent=None if channel else USER_AGENT,
        locale="en-MY",
        timezone_id="Asia/Kuala_Lumpur",
        viewport={"width": 1366, "height": 900} if headless else None,
    )


async def _block_heavy(route: Route) -> None:
    if route.request.resource_type in _BLOCKED_RESOURCES:
        await route.abort()
    else:
        await route.continue_()

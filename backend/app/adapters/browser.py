"""Shared Playwright browser for the public-page connectors.

One persistent Chromium profile is shared by every adapter, so region cookies and any one-time
developer login (Shopee, Taobao) survive restarts. Pages are opened per request under a concurrency
limit, and heavy resources (images, fonts, media) are not downloaded.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import BrowserContext, Page, Playwright, Route, async_playwright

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


class BrowserPool:
    def __init__(self, profile_dir: Path, headless: bool = True, max_pages: int = 6) -> None:
        self._profile_dir = profile_dir
        self._headless = headless
        self._pages = asyncio.Semaphore(max_pages)
        self._lock = asyncio.Lock()
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None

    async def _ensure_started(self) -> BrowserContext:
        async with self._lock:
            if self._context is None:
                self._profile_dir.mkdir(parents=True, exist_ok=True)
                self._playwright = await async_playwright().start()
                self._context = await self._playwright.chromium.launch_persistent_context(
                    str(self._profile_dir),
                    headless=self._headless,
                    user_agent=USER_AGENT,
                    locale="en-MY",
                    timezone_id="Asia/Kuala_Lumpur",
                    viewport={"width": 1366, "height": 900},
                )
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
            if self._context is not None:
                await self._context.close()
                self._context = None
            if self._playwright is not None:
                await self._playwright.stop()
                self._playwright = None


async def _block_heavy(route: Route) -> None:
    if route.request.resource_type in _BLOCKED_RESOURCES:
        await route.abort()
    else:
        await route.continue_()

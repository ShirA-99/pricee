"""Shared browser for the public-page connectors.

Two modes:
- attach (PRICEE_BROWSER_CDP_URL set): connect to a normal Google Chrome started by
  scripts/start_chrome.py. Chrome runs without automation switches, so the shopper-style logins done by
  hand in that window (Shopee, Taobao) work and are reused. Pricee only opens and closes its own tabs.
- launch (default): start Chrome/Chromium through Playwright with a persistent profile. Enough for
  Lazada and AliExpress, which don't need a login. With `stealth` on (the default), the automation
  tell-tales Playwright leaves are removed first (app/adapters/stealth.py), which keeps Shopee from
  answering with a verification check.

In attach mode each marketplace keeps one warm tab that is navigated for every request (the governor makes
sure there is only one request per marketplace at a time), and pages load normally, as they would for a
shopper. In launch mode pages are opened per request under a concurrency limit, without images, fonts
and media.
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from app.adapters import stealth as stealth_mode
from app.adapters.driver import DRIVER, Browser, BrowserContext, Page, Playwright, Route, async_playwright

log = logging.getLogger(__name__)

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
                 cdp_url: str = "", stealth: bool = True) -> None:
        self._profile_dir = profile_dir
        self._headless = headless
        self._channel = channel or None
        self._cdp_url = cdp_url
        self._stealth = stealth and not cdp_url  # an attached Chrome has no automation switches to hide
        self._ua_override: dict[str, Any] | None = None
        self._pages = asyncio.Semaphore(max_pages)
        self._lock = asyncio.Lock()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._warm: dict[str, Page] = {}
        self._busy: set[str] = set()
        self._last_used: dict[str, float] = {}

    @property
    def attached(self) -> bool:
        return bool(self._cdp_url)

    async def _ensure_started(self) -> BrowserContext:
        async with self._lock:
            if self._context is not None and (self._browser is None or self._browser.is_connected()):
                return self._context
            if self._playwright is None:
                self._playwright = await async_playwright().start()
                log.info("Browser driver: %s", DRIVER)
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
                                                     self._channel, self._stealth)
                if self._stealth:
                    self._ua_override = await stealth_mode.prepare_context(self._context)
            await self._context.add_cookies(REGION_COOKIES)
            return self._context

    @asynccontextmanager
    async def page(self, key: str | None = None, block_resources: bool = True) -> AsyncIterator[Page]:
        """A tab for one request: the marketplace's warm tab in attach mode, otherwise a fresh one."""
        context = await self._ensure_started()
        if key and self.attached:
            page = await self._warm_page(key, context)
            self._busy.add(key)
            try:
                yield page
            finally:
                self._busy.discard(key)
                self._last_used[key] = time.monotonic()
            return
        async with self._pages:
            page = await self._new_page(context)
            if block_resources:
                await page.route("**/*", _block_heavy)
            try:
                yield page
            finally:
                await page.close()

    async def _warm_page(self, key: str, context: BrowserContext) -> Page:
        page = self._warm.get(key)
        if page is None or page.is_closed():
            page = await self._new_page(context)
            self._warm[key] = page
        return page

    async def _new_page(self, context: BrowserContext) -> Page:
        page = await context.new_page()
        if self._stealth:
            await stealth_mode.prepare_page(context, page, self._ua_override)
        return page

    async def close_idle(self, max_idle_seconds: float, keep: set[str] = frozenset()) -> list[str]:
        """Close marketplace tabs nobody has used for a while (the next search opens a fresh one).

        Tabs in use, and those in `keep` (a marketplace waiting for a person to solve a check), stay open.
        """
        now = time.monotonic()
        closed = []
        for key, page in list(self._warm.items()):
            if key in self._busy or key in keep or now - self._last_used.get(key, now) < max_idle_seconds:
                continue
            self._warm.pop(key, None)
            self._last_used.pop(key, None)
            if not page.is_closed():
                try:
                    await page.close()
                except Exception:
                    log.debug("Couldn't close the idle %s tab", key, exc_info=True)
            closed.append(key)
        if closed:
            log.info("Closed idle tabs: %s", ", ".join(closed))
        return closed

    def warm_page(self, key: str) -> Page | None:
        """The marketplace's open tab, if any (used to watch a verification check being solved)."""
        page = self._warm.get(key)
        return page if page is not None and not page.is_closed() else None

    async def show(self, key: str) -> None:
        """Bring the marketplace's tab to the front so a person can complete a check there."""
        if (page := self.warm_page(key)) is not None:
            try:
                await page.bring_to_front()
            except Exception:
                log.debug("Couldn't bring the %s tab to the front", key, exc_info=True)

    async def close(self) -> None:
        async with self._lock:
            for page in self._warm.values():
                if not page.is_closed():
                    try:
                        await page.close()
                    except Exception:
                        pass
            self._warm.clear()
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
                         channel: str | None, stealth: bool = True) -> BrowserContext:
    """Persistent profile for launch mode."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    return await playwright.chromium.launch_persistent_context(
        str(profile_dir),
        channel=channel,
        headless=headless,
        args=stealth_mode.LAUNCH_ARGS if stealth else None,
        ignore_default_args=stealth_mode.IGNORE_DEFAULT_ARGS if stealth else None,
        # Installed Chrome reports its own, current user agent, and in stealth mode the "Headless" marker is
        # removed per tab (keeping version and client hints true); otherwise the bundled build needs one set.
        user_agent=None if channel or stealth else USER_AGENT,
        locale="en-MY",
        timezone_id="Asia/Kuala_Lumpur",
        viewport={"width": 1366, "height": 900} if headless else None,
        # Headless reports an 800x600 screen, smaller than the window: a common giveaway.
        screen={"width": 1920, "height": 1080} if headless else None,
    )


@asynccontextmanager
async def listening(page: Page, event: str, handler: Callable[..., Any]) -> AsyncIterator[None]:
    """Attach an event handler for one request only (warm tabs are reused, so handlers must not pile up)."""
    page.on(event, handler)
    try:
        yield
    finally:
        page.remove_listener(event, handler)


async def _block_heavy(route: Route) -> None:
    if route.request.resource_type in _BLOCKED_RESOURCES:
        await route.abort()
    else:
        await route.continue_()

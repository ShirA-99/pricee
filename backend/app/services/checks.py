"""Watches marketplaces that asked for a verification check, and resumes them once a person has solved it.

When a governor reports a check, the watcher brings that marketplace's tab to the front of Pricee's
Chrome so the person at the PC sees it. Every few seconds it looks at the tab: once it no longer shows a
check or login page, it runs one small probe search, and if that works the marketplace is live again.
Nothing here solves a check; it only notices that a person has.
"""

import asyncio
import logging
import time
from collections.abc import Callable

from app.adapters.base import looks_like_check
from app.adapters.browser import BrowserPool
from app.adapters.governor import GovernedAdapter
from app.schemas import Platform

log = logging.getLogger(__name__)


class CheckWatcher:
    def __init__(self, governed: dict[Platform, GovernedAdapter], browser: BrowserPool | None,
                 interval_seconds: float = 10.0, probe_gap_seconds: float = 60.0,
                 clock: Callable[[], float] = time.monotonic, tab_idle_seconds: float = 0.0) -> None:
        self._governed = governed
        self._browser = browser
        self._interval = interval_seconds
        self._tab_idle = tab_idle_seconds
        self._probe_gap = probe_gap_seconds
        self._clock = clock
        self._shown: set[Platform] = set()
        self._last_probe: dict[Platform, float] = {}

    async def run(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            try:
                await self.tick()
            except Exception:
                log.exception("Check watcher failed")

    async def tick(self) -> None:
        if self._tab_idle > 0 and self._browser is not None and self._browser.attached:
            # tidy up: close tabs nobody used for a while, but never one showing a check to be solved
            waiting = {p.value for p, a in self._governed.items() if a.governor.needs_check()}
            await self._browser.close_idle(self._tab_idle, keep=waiting)
        for platform, adapter in self._governed.items():
            if not adapter.governor.needs_check():
                self._shown.discard(platform)
                continue
            if self._browser is None or not self._browser.attached:
                continue  # nobody can solve it in a headless browser; the cool-down simply runs out
            if platform not in self._shown:
                self._shown.add(platform)
                await self._browser.show(platform.value)
            page = self._browser.warm_page(platform.value)
            if page is None or looks_like_check(page.url) or page.url in ("", "about:blank"):
                continue
            await self._probe(platform, adapter)

    async def resume(self, platform: Platform) -> bool:
        """'I've done it, check now': probe straight away."""
        adapter = self._governed.get(platform)
        if adapter is None:
            return False
        if not adapter.governor.needs_check():
            return True
        return await self._probe(platform, adapter, force=True)

    async def _probe(self, platform: Platform, adapter: GovernedAdapter, force: bool = False) -> bool:
        now = self._clock()
        if not force and now - self._last_probe.get(platform, -1e9) < self._probe_gap:
            return False
        self._last_probe[platform] = now
        ok = await adapter.probe()
        if ok:
            self._shown.discard(platform)
            log.info("%s check solved; marketplace resumed", platform.value)
        return ok

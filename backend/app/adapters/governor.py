"""Politeness and verification-check handling, one governor per marketplace.

Pricee behaves like one considerate shopper per marketplace rather than a burst of parallel tabs:
- one request at a time per marketplace, with a minimum gap between them (lengthened at random, so the
  requests don't arrive on a fixed beat);
- an hourly request budget;
- after a verification check (or a login prompt), no requests at all for a cool-down period that grows
  on repeated checks (10 min, 20, 40, ... up to 2 h). A person solves the check in Pricee's Chrome; the
  check watcher (or POST /api/platforms/{p}/resume) then probes once and lifts the cool-down.

Checks are never solved automatically and there are no rotating proxies. The launched browser does hide
Playwright's automation tell-tales (app/adapters/stealth.py), but never pretends to be a different machine.
"""

import asyncio
import heapq
import itertools
import logging
import random
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery
from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Platform, ProductListing, ReviewSet

log = logging.getLogger(__name__)

NAMES = {Platform.SHOPEE: "Shopee", Platform.LAZADA: "Lazada", Platform.TAOBAO: "Taobao",
         Platform.ALIEXPRESS: "AliExpress", Platform.TIKTOK: "TikTok Shop"}


@dataclass(frozen=True)
class Politeness:
    min_gap_seconds: float = 2.0
    gap_jitter: float = 0.0  # each gap is min_gap × (1 + random 0..gap_jitter)
    hourly_budget: int = 90
    max_wait_seconds: float = 15.0
    cooldown_base_seconds: float = 600.0
    cooldown_max_seconds: float = 7200.0


class PlatformGovernor:
    def __init__(self, platform: Platform, politeness: Politeness,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self.platform = platform
        self._p = politeness
        self._clock = clock
        self._sleep = sleep
        # A small priority queue instead of a lock: reading the shopper's own product (which the whole
        # comparison waits for) goes ahead of searches.
        self._busy = False
        self._waiters: list[tuple[int, int, asyncio.Future[None]]] = []
        self._tickets = itertools.count()
        self._last_end: float | None = None
        self._recent: deque[float] = deque()  # request start times within the last hour
        self._blocked_until = 0.0
        self._blocked_at: datetime | None = None
        self._checks_in_a_row = 0
        self.reason: str | None = None

    @property
    def name(self) -> str:
        return NAMES.get(self.platform, self.platform.value)

    # -- state -------------------------------------------------------------------------------------

    def needs_check(self) -> bool:
        return self._clock() < self._blocked_until

    def status(self) -> dict[str, object]:
        if not self.needs_check():
            return {"state": "ready", "until": None, "reason": None}
        remaining = self._blocked_until - self._clock()
        until = datetime.now(UTC) + timedelta(seconds=remaining)
        return {"state": "needs_check", "until": until.isoformat(), "reason": self.reason}

    def check_message(self) -> str:
        return (f"{self.name} needs a quick check: solve it in the Pricee Chrome window on the PC. "
                "Pricee will resume by itself once it's done.")

    def report_check(self, reason: str) -> None:
        self._checks_in_a_row += 1
        cooldown = min(self._p.cooldown_base_seconds * 2 ** (self._checks_in_a_row - 1), self._p.cooldown_max_seconds)
        self._blocked_until = self._clock() + cooldown
        self._blocked_at = datetime.now(UTC)
        self.reason = reason
        log.warning("%s asked for a check; pausing it for %.0f min", self.name, cooldown / 60)

    def report_success(self) -> None:
        self._checks_in_a_row = 0

    def resume(self) -> None:
        self._blocked_until = 0.0
        self.reason = None
        log.info("%s resumed", self.name)

    # -- pacing ------------------------------------------------------------------------------------

    async def _acquire(self, priority: int) -> None:
        if not self._busy and not self._waiters:
            self._busy = True
            return
        turn: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        heapq.heappush(self._waiters, (priority, next(self._tickets), turn))
        try:
            async with asyncio.timeout(self._p.max_wait_seconds):
                await asyncio.shield(turn)
        except BaseException as exc:  # timed out, or the caller was cancelled while waiting
            if turn.done() and not turn.cancelled():  # handed over just as we gave up: pass it on
                self._release()
            else:
                turn.cancel()  # skipped when its turn comes
            if isinstance(exc, TimeoutError):
                raise AdapterError(f"{self.name} is busy with other searches right now.", kind="busy") from exc
            raise

    def _release(self) -> None:
        while self._waiters:
            _, _, turn = heapq.heappop(self._waiters)
            if not turn.done():
                turn.set_result(None)  # stays busy: handed straight to the next request
                return
        self._busy = False

    @asynccontextmanager
    async def slot(self, ignore_block: bool = False, priority: int = 1) -> AsyncIterator[None]:
        """Hold the marketplace for one request (raises AdapterError 'check' or 'busy' instead of waiting).

        Lower `priority` goes first: 0 for reading the source product, 1 for searches.
        """
        if self.needs_check() and not ignore_block:
            raise AdapterError(self.check_message(), kind="check")
        await self._acquire(priority)
        try:
            now = self._clock()
            while self._recent and now - self._recent[0] > 3600:
                self._recent.popleft()
            if len(self._recent) >= self._p.hourly_budget:
                raise AdapterError(f"Pricee has reached its hourly limit for {self.name}.", kind="busy")
            gap = self._p.min_gap_seconds * (1 + random.uniform(0, self._p.gap_jitter))
            if self._last_end is not None and (wait := self._last_end + gap - now) > 0:
                await self._sleep(wait)
            self._recent.append(self._clock())
            try:
                yield
            finally:
                self._last_end = self._clock()
        finally:
            self._release()


class GovernedAdapter(PlatformAdapter):
    """Runs every live request of a marketplace through its governor and reports checks to it."""

    PROBE = SearchQuery("usb c cable", limit=1, refresh=True)

    def __init__(self, inner: PlatformAdapter, governor: PlatformGovernor) -> None:
        self.platform = inner.platform  # type: ignore[misc]
        self._inner = inner
        self.governor = governor

    async def _run(self, call: Callable[[], Awaitable[object]], probing: bool = False,  # noqa: ANN202
                   priority: int = 1):
        async with self.governor.slot(ignore_block=probing, priority=priority):
            try:
                result = await call()
            except AdapterError as exc:
                if exc.kind == "check":
                    if not probing:  # a probe that still meets the check keeps the current cool-down
                        self.governor.report_check(str(exc))
                    raise AdapterError(self.governor.check_message(), kind="check") from exc
                raise
        self.governor.report_success()
        return result

    async def search(self, query: SearchQuery) -> list[ProductListing]:
        return await self._run(lambda: self._inner.search(query))  # type: ignore[return-value]

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        return await self._run(lambda: self._inner.get_product(source, refresh),  # type: ignore[return-value]
                               priority=0)

    def reads_reviews(self) -> bool:
        return self._inner.reads_reviews()

    async def get_reviews(self, listing: ProductListing) -> ReviewSet:
        """Reviews wait behind searches and product reads (priority 2)."""
        if not self._inner.reads_reviews():
            raise NotImplementedError(f"{self.platform} reviews are not supported.")
        return await self._run(lambda: self._inner.get_reviews(listing), priority=2)  # type: ignore[return-value]

    async def probe(self) -> bool:
        """One small live search, even while cooling down; lifts the cool-down when it works."""
        try:
            await self._run(lambda: self._inner.search(self.PROBE), probing=True)
        except AdapterError:
            return False
        except Exception:
            log.exception("Probe failed on %s", self.platform)
            return False
        self.governor.resume()
        return True

    async def is_available(self) -> bool:
        return await self._inner.is_available()

"""Governor (pacing, budget, check cool-down), stale-while-revalidate cache, and the check watcher."""

import asyncio
from datetime import UTC, datetime, timedelta

import diskcache
import pytest

from app.adapters.base import AdapterError, SearchQuery, StaleResults, looks_like_check
from app.adapters.cache import CachedAdapter, search_key
from app.adapters.governor import GovernedAdapter, PlatformGovernor, Politeness
from app.adapters.taobao import wants_a_person
from app.schemas import Platform
from app.services.checks import CheckWatcher
from tests.conftest import FakeAdapter, listing


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 3))
        self.now += seconds


def governor(clock: FakeClock, **kwargs) -> PlatformGovernor:
    return PlatformGovernor(Platform.SHOPEE, Politeness(**{"min_gap_seconds": 4.0, **kwargs}),
                            clock=clock, sleep=clock.sleep)


# -- governor ------------------------------------------------------------------------------------------


async def test_requests_are_spaced_by_the_minimum_gap() -> None:
    clock = FakeClock()
    gov = governor(clock)
    for _ in range(3):
        async with gov.slot():
            clock.now += 1.0  # the request itself takes a second
    assert clock.slept == [4.0, 4.0]  # gap measured from the end of the previous request


async def test_one_request_at_a_time_per_marketplace() -> None:
    gov = PlatformGovernor(Platform.LAZADA, Politeness(min_gap_seconds=0))
    running, peak = 0, 0

    async def request() -> None:
        nonlocal running, peak
        async with gov.slot():
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1

    await asyncio.gather(*(request() for _ in range(5)))
    assert peak == 1


async def test_queue_wait_beyond_the_limit_is_busy() -> None:
    gov = PlatformGovernor(Platform.LAZADA, Politeness(min_gap_seconds=0, max_wait_seconds=0.05))
    async with gov.slot():
        with pytest.raises(AdapterError) as err:
            async with gov.slot():
                pass
    assert err.value.kind == "busy"


async def test_hourly_budget() -> None:
    clock = FakeClock()
    gov = governor(clock, min_gap_seconds=0, hourly_budget=2)
    for _ in range(2):
        async with gov.slot():
            pass
    with pytest.raises(AdapterError) as err:
        async with gov.slot():
            pass
    assert err.value.kind == "busy"
    clock.now += 3601  # an hour later the budget is back
    async with gov.slot():
        pass


async def test_check_cool_down_escalates_and_resume_clears_it() -> None:
    clock = FakeClock()
    gov = governor(clock, cooldown_base_seconds=600, cooldown_max_seconds=1500)
    gov.report_check("verify page")
    assert gov.needs_check() and gov.status()["state"] == "needs_check"
    with pytest.raises(AdapterError) as err:
        async with gov.slot():
            pass
    assert err.value.kind == "check" and "Pricee Chrome" in str(err.value)
    clock.now += 601
    assert not gov.needs_check()  # the cool-down runs out by itself
    gov.report_check("again")
    clock.now += 1199
    assert gov.needs_check()  # second check: 20 minutes
    gov.report_check("and again")
    clock.now += 1501
    assert not gov.needs_check()  # capped at the maximum
    gov.report_check("once more")
    gov.resume()
    assert not gov.needs_check() and gov.status()["state"] == "ready"


async def test_success_resets_the_escalation() -> None:
    clock = FakeClock()
    gov = governor(clock, cooldown_base_seconds=600)
    gov.report_check("x")
    clock.now += 601
    gov.report_success()
    gov.report_check("y")
    clock.now += 601
    assert not gov.needs_check()  # back to 10 minutes, not 20


async def test_governed_adapter_reports_checks_and_probe_resumes() -> None:
    inner = FakeAdapter(Platform.SHOPEE, error=AdapterError("verify", kind="check"))
    adapter = GovernedAdapter(inner, PlatformGovernor(Platform.SHOPEE, Politeness(min_gap_seconds=0)))
    with pytest.raises(AdapterError) as err:
        await adapter.search(SearchQuery("anker"))
    assert err.value.kind == "check" and adapter.governor.needs_check()
    calls = len(inner.queries)
    with pytest.raises(AdapterError):
        await adapter.search(SearchQuery("anker"))
    assert len(inner.queries) == calls  # cooling down: the marketplace isn't contacted at all

    assert await adapter.probe() is False  # still blocked: the probe fails and keeps the cool-down
    assert adapter.governor.needs_check()
    inner.error = None
    inner.results = [listing(Platform.SHOPEE, "1", "USB C cable", "5.00")]
    assert await adapter.probe() is True
    assert not adapter.governor.needs_check()
    assert await adapter.search(SearchQuery("anker")) == inner.results


async def test_ordinary_errors_do_not_cool_down() -> None:
    inner = FakeAdapter(Platform.LAZADA, error=AdapterError("didn't load"))
    adapter = GovernedAdapter(inner, PlatformGovernor(Platform.LAZADA, Politeness(min_gap_seconds=0)))
    with pytest.raises(AdapterError):
        await adapter.search(SearchQuery("anker"))
    assert not adapter.governor.needs_check()


# -- cache ---------------------------------------------------------------------------------------------


@pytest.fixture
def cache(tmp_path):
    with diskcache.Cache(str(tmp_path / "cache")) as c:
        yield c


class Now:
    def __init__(self) -> None:
        self.value = datetime(2026, 11, 17, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.value


async def test_fresh_hit_skips_the_marketplace(cache) -> None:
    inner = FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "1", "Anker power bank", "99.00")])
    adapter = CachedAdapter(inner, cache, ttl_seconds=3600)
    first = await adapter.search(SearchQuery("anker power bank"))
    second = await adapter.search(SearchQuery("power bank anker"))  # same words, other order
    assert first == second and len(inner.queries) == 1


async def test_saved_results_are_used_when_live_search_fails(cache) -> None:
    now = Now()
    saved = [listing(Platform.SHOPEE, "1", "Anker power bank", "99.00")]
    inner = FakeAdapter(Platform.SHOPEE, saved)
    adapter = CachedAdapter(inner, cache, ttl_seconds=3600, stale_seconds=86400, clock=now)
    await adapter.search(SearchQuery("anker"))
    now.value += timedelta(hours=3)  # stale now
    inner.error = AdapterError("Shopee needs a quick check", kind="check")
    with pytest.raises(StaleResults) as stale:
        await adapter.search(SearchQuery("anker"))
    assert stale.value.listings == saved
    assert stale.value.saved_at == datetime(2026, 11, 17, 12, 0, tzinfo=UTC)  # honest age
    assert "check" in stale.value.reason


async def test_no_saved_results_means_the_error_is_raised(cache) -> None:
    inner = FakeAdapter(Platform.SHOPEE, error=AdapterError("blocked", kind="check"))
    with pytest.raises(AdapterError):
        await CachedAdapter(inner, cache, ttl_seconds=3600).search(SearchQuery("anker"))


async def test_slow_marketplace_falls_back_within_the_deadline(cache) -> None:
    now = Now()
    inner = FakeAdapter(Platform.TAOBAO, [listing(Platform.TAOBAO, "1", "Anker", "50.00")])
    adapter = CachedAdapter(inner, cache, ttl_seconds=60, live_deadline_seconds=0.05, clock=now)
    await adapter.search(SearchQuery("anker"))
    now.value += timedelta(minutes=5)
    inner.delay = 1.0
    with pytest.raises(StaleResults) as stale:
        await adapter.search(SearchQuery("anker"))
    assert "slow" in stale.value.reason


async def test_identical_searches_share_one_live_request(cache) -> None:
    inner = FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "1", "Anker", "50.00")], delay=0.05)
    adapter = CachedAdapter(inner, cache, ttl_seconds=3600)
    results = await asyncio.gather(*(adapter.search(SearchQuery("anker", refresh=True)) for _ in range(4)))
    assert len(inner.queries) == 1 and all(r == results[0] for r in results)


async def test_entries_from_the_old_format_are_still_read(cache) -> None:
    old = listing(Platform.LAZADA, "1", "Anker", "50.00")
    cache.set(search_key("lazada", "anker"), [old.model_dump(mode="json")])
    inner = FakeAdapter(Platform.LAZADA)
    adapter = CachedAdapter(inner, cache, ttl_seconds=10**9)
    assert await adapter.search(SearchQuery("anker")) == [old] and not inner.queries


# -- check detection and the watcher -------------------------------------------------------------------


def test_check_pages_are_recognised() -> None:
    assert looks_like_check("https://shopee.com.my/verify/captcha?x=1")
    assert looks_like_check("https://www.lazada.com.my/catalog/?q=a", "<script>_____tmd_____</script>")
    assert not looks_like_check("https://www.lazada.com.my/catalog/?q=anker", "<html>results</html>")


def test_taobao_token_retries_are_not_checks() -> None:
    assert wants_a_person({"ret": ["FAIL_SYS_USER_VALIDATE::verify"]})
    assert not wants_a_person({"ret": ["FAIL_SYS_TOKEN_EXOIRED::retry"]})


class FakePage:
    def __init__(self, url: str) -> None:
        self.url = url


class FakeBrowser:
    attached = True

    def __init__(self, url: str) -> None:
        self.page = FakePage(url)
        self.shown: list[str] = []

    def warm_page(self, key: str) -> FakePage:
        return self.page

    async def show(self, key: str) -> None:
        self.shown.append(key)


async def test_watcher_shows_the_tab_and_resumes_once_the_check_is_solved() -> None:
    inner = FakeAdapter(Platform.SHOPEE, [listing(Platform.SHOPEE, "1", "cable", "5.00")])
    adapter = GovernedAdapter(inner, PlatformGovernor(Platform.SHOPEE, Politeness(min_gap_seconds=0)))
    adapter.governor.report_check("verify page")
    browser = FakeBrowser("https://shopee.com.my/verify/captcha")
    watcher = CheckWatcher({Platform.SHOPEE: adapter}, browser, probe_gap_seconds=0)  # type: ignore[arg-type]

    await watcher.tick()
    assert browser.shown == ["shopee"] and not inner.queries  # still on the check page: no probe
    await watcher.tick()
    assert browser.shown == ["shopee"]  # brought to the front once

    browser.page.url = "https://shopee.com.my/search?keyword=anker"  # the person solved it
    await watcher.tick()
    assert len(inner.queries) == 1 and not adapter.governor.needs_check()


async def test_manual_resume() -> None:
    inner = FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "1", "cable", "5.00")])
    adapter = GovernedAdapter(inner, PlatformGovernor(Platform.LAZADA, Politeness(min_gap_seconds=0)))
    adapter.governor.report_check("punish page")
    watcher = CheckWatcher({Platform.LAZADA: adapter}, None)
    assert await watcher.resume(Platform.LAZADA) is True
    assert not adapter.governor.needs_check()


async def test_source_product_reads_jump_the_queue() -> None:
    gov = PlatformGovernor(Platform.SHOPEE, Politeness(min_gap_seconds=0))
    order: list[str] = []
    release = asyncio.Event()

    async def request(name: str, priority: int) -> None:
        async with gov.slot(priority=priority):
            order.append(name)
            if name == "first":
                await release.wait()

    first = asyncio.create_task(request("first", 1))
    await asyncio.sleep(0)
    searches = [asyncio.create_task(request(f"search{i}", 1)) for i in range(2)]
    await asyncio.sleep(0)
    source = asyncio.create_task(request("source", 0))
    await asyncio.sleep(0)
    release.set()
    await asyncio.gather(first, source, *searches)
    assert order == ["first", "source", "search0", "search1"]


async def test_a_cancelled_waiter_never_blocks_the_marketplace() -> None:
    gov = PlatformGovernor(Platform.TAOBAO, Politeness(min_gap_seconds=0))
    release = asyncio.Event()

    async def holder() -> None:
        async with gov.slot():
            await release.wait()

    async def waiter() -> None:
        async with gov.slot():
            pass

    held = asyncio.create_task(holder())
    await asyncio.sleep(0)
    waiting = asyncio.create_task(waiter())
    await asyncio.sleep(0)
    waiting.cancel()  # e.g. the comparison timed out
    release.set()
    await held
    async with asyncio.timeout(1):  # the marketplace is free again
        async with gov.slot():
            pass


async def test_gaps_are_irregular_but_never_shorter_than_the_minimum() -> None:
    clock = FakeClock()
    gov = governor(clock, gap_jitter=0.5)
    for _ in range(8):
        async with gov.slot():
            pass
    assert all(4.0 <= gap <= 6.0 for gap in clock.slept)
    assert len(set(clock.slept)) > 1  # not a fixed beat

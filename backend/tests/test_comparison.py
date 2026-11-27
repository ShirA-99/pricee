from decimal import Decimal

from app.extraction.url_parser import parse_source_url
from app.schemas import InputType, JobState, Platform, PlatformState
from app.services.container import build_services
from tests.conftest import FakeAdapter, listing

SOURCE_URL = "https://shopee.com.my/product/1/100"
TITLE = "Anker PowerCore 10000mAh Power Bank"


def source_listing():
    return listing(Platform.SHOPEE, "100", TITLE, "99.00", brand_model="Anker PowerCore",
                   product_url="https://shopee.com.my/product/1/100", shipping_fee=Decimal("4.90"))


async def run(settings, fx, adapters):
    services = build_services(settings, adapters={a.platform: a for a in adapters}, fx=fx)
    job = services.jobs.create(InputType.LINK)
    parsed = parse_source_url(SOURCE_URL, settings.allowed_source_domains)
    await services.comparison.compare_link(job, parsed)
    return job


async def test_ranks_by_true_total_and_marks_best_deal(settings, fx) -> None:
    adapters = [
        FakeAdapter(Platform.SHOPEE, [source_listing()], source=source_listing()),
        FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", f"{TITLE} Black", "85.00",
                                              shipping_fee=Decimal("4.90"))]),
    ]
    job = await run(settings, fx, adapters)

    assert job.state == JobState.COMPLETED
    assert job.source and job.source.search_terms.startswith("anker powercore")
    assert [r.listing.platform for r in job.results] == [Platform.LAZADA, Platform.SHOPEE]
    assert job.results[0].is_best_deal and job.results[0].rank == 1
    # source listing is not duplicated by its own search hit
    assert sum(r.is_source for r in job.results) == 1 and len(job.results) == 2
    assert job.platforms[Platform.TAOBAO].state == PlatformState.UNSUPPORTED


async def test_slow_and_failing_platforms_give_partial_results(settings, fx) -> None:
    adapters = [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", TITLE, "80.00")], delay=5),
        FakeAdapter(Platform.ALIEXPRESS, error=RuntimeError("blocked")),
    ]
    job = await run(settings, fx, adapters)

    assert job.state == JobState.COMPLETED
    assert job.platforms[Platform.LAZADA].state == PlatformState.TIMEOUT
    assert job.platforms[Platform.ALIEXPRESS].state == PlatformState.FAILED
    assert [r.listing.platform for r in job.results] == [Platform.SHOPEE]
    assert any("Lazada" in w for w in job.warnings) and any("AliExpress" in w for w in job.warnings)


async def test_low_confidence_results_rank_after_matches(settings, fx) -> None:
    unrelated = listing(Platform.LAZADA, "8", "Kitchen dish drying rack", "5.00")
    job = await run(settings, fx, [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, [unrelated]),
    ])
    assert job.results[-1].listing.product_id == "8"
    assert job.results[-1].match.low_confidence and not job.results[-1].is_best_deal
    assert job.results[0].is_best_deal


async def test_only_a_strong_match_can_be_the_best_deal(settings, fx) -> None:
    # Cheaper but only a possible match (shares some words), versus the source itself
    possible = listing(Platform.LAZADA, "9", "Anker PowerCore charger cable", "20.00")
    job = await run(settings.model_copy(update={"match_threshold": 0.3}), fx, [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, [possible]),
    ])
    first, second = job.results
    assert first.is_source and first.is_best_deal and first.match.strong
    assert second.listing.product_id == "9" and not second.match.strong and not second.match.low_confidence
    assert not second.is_best_deal


async def test_caps_results_per_platform(settings, fx) -> None:
    many = [listing(Platform.LAZADA, str(i), TITLE, f"{90 + i}.00") for i in range(6)]
    job = await run(settings, fx, [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, many),
    ])
    assert sum(r.listing.platform == Platform.LAZADA for r in job.results) == settings.max_results_per_platform


async def test_source_failure_fails_job_with_message(settings, fx) -> None:
    job = await run(settings, fx, [FakeAdapter(Platform.SHOPEE, error=RuntimeError())])
    assert job.state == JobState.FAILED
    assert job.error and "Shopee" in job.error


async def test_unconnected_source_platform(settings, fx) -> None:
    job = await run(settings, fx, [])
    assert job.state == JobState.FAILED and "isn't available yet" in (job.error or "")


async def test_saved_results_are_used_and_labelled_when_a_marketplace_needs_a_check(settings, fx) -> None:
    from datetime import UTC, datetime, timedelta

    from app.adapters.base import AdapterError, StaleResults

    saved_at = datetime.now(UTC) - timedelta(hours=2)
    stale = StaleResults([listing(Platform.LAZADA, "7", TITLE, "80.00")], "Lazada needs a quick check", saved_at)
    adapters = [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, error=stale),
        FakeAdapter(Platform.ALIEXPRESS, error=AdapterError("AliExpress needs a quick check", kind="check")),
    ]
    job = await run(settings, fx, adapters)

    lazada = job.platforms[Platform.LAZADA]
    assert lazada.state == PlatformState.DONE and lazada.saved_at == saved_at
    assert lazada.message == "Saved results from 2 h ago (Lazada asked for a check)"
    assert any(r.listing.platform == Platform.LAZADA for r in job.results)
    aliexpress = job.platforms[Platform.ALIEXPRESS]
    assert aliexpress.state == PlatformState.FAILED and aliexpress.needs_check
    assert "needs a quick check" in (aliexpress.message or "")


async def test_search_by_product_name(settings, fx) -> None:
    adapters = [
        FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", f"{TITLE} Black", "85.00"),
                                      listing(Platform.LAZADA, "8", "Xiaomi 20000mAh Power Bank", "70.00")]),
        FakeAdapter(Platform.ALIEXPRESS, [listing(Platform.ALIEXPRESS, "9", TITLE, "60.00")]),
    ]
    services = build_services(settings, adapters={a.platform: a for a in adapters}, fx=fx)
    job = services.jobs.create(InputType.TEXT)
    await services.comparison.compare_text(job, "  anker powercore   10000mah ")

    assert job.state == JobState.COMPLETED
    assert job.source and job.source.input_type == InputType.TEXT
    assert job.source.title == "anker powercore 10000mah" and job.source.search_terms
    assert adapters[0].queries[0].text == job.source.search_terms
    titles = [r.listing.title for r in job.results]
    assert titles and "Xiaomi" not in titles[0]  # the named product ranks before a different one


async def test_empty_name_fails_with_a_hint(settings, fx) -> None:
    services = build_services(settings, adapters={}, fx=fx)
    job = services.jobs.create(InputType.TEXT)
    await services.comparison.compare_text(job, " !! ")
    assert job.state == JobState.FAILED and "product name" in (job.error or "")


async def test_a_listing_far_below_the_others_is_flagged_and_never_the_best_deal(settings, fx) -> None:
    job = await run(settings, fx, [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", TITLE, "95.00", shipping_fee=Decimal("4.90"))]),
        FakeAdapter(Platform.ALIEXPRESS, [listing(Platform.ALIEXPRESS, "8", TITLE, "25.00",
                                                  shipping_fee=Decimal("0"))]),
    ])
    suspicious = next(r for r in job.results if r.listing.product_id == "8")
    assert suspicious.match.price_warning and "far below" in suspicious.match.price_warning
    assert not suspicious.match.strong and not suspicious.is_best_deal
    best = next(r for r in job.results if r.is_best_deal)
    assert best.listing.product_id == "7"


async def test_no_flag_without_three_strong_matches(settings, fx) -> None:
    job = await run(settings, fx, [
        FakeAdapter(Platform.SHOPEE, [], source=source_listing()),
        FakeAdapter(Platform.ALIEXPRESS, [listing(Platform.ALIEXPRESS, "8", TITLE, "25.00",
                                                  shipping_fee=Decimal("0"))]),
    ])
    assert all(r.match.price_warning is None for r in job.results)


async def test_a_cluster_of_cheap_listings_is_not_flagged(settings, fx) -> None:
    # Most strong matches are ~RM80 and two expensive look-alikes inflate the median: the cheap ones are the real
    # product, so nothing may be flagged (and the Best Deal stays a cheap one).
    cheap = [listing(Platform.LAZADA, f"c{i}", TITLE, f"{25 + i}.00", shipping_fee=Decimal("0")) for i in range(3)]
    dear = [listing(Platform.ALIEXPRESS, f"d{i}", TITLE, f"{390 + i}.00", shipping_fee=Decimal("0")) for i in range(3)]
    job = await run(settings.model_copy(update={"max_results_per_platform": 3}), fx, [
        FakeAdapter(Platform.SHOPEE, [], source=listing(Platform.SHOPEE, "100", TITLE, "380.00",
                                                       product_url=SOURCE_URL, shipping_fee=Decimal("0"))),
        FakeAdapter(Platform.LAZADA, cheap), FakeAdapter(Platform.ALIEXPRESS, dear),
    ])
    assert all(r.match.price_warning is None for r in job.results)
    assert next(r for r in job.results if r.is_best_deal).listing.platform == Platform.LAZADA


async def test_a_flag_from_an_earlier_marketplace_does_not_stick(settings, fx) -> None:
    # The ranking is republished as each marketplace answers. After Lazada, the RM25 listing looks far too cheap
    # next to the ~RM390 ones; once AliExpress adds three more at ~RM27, cheap is typical and the flag must go.
    first = [listing(Platform.LAZADA, "c0", TITLE, "25.00", shipping_fee=Decimal("0")),
             listing(Platform.LAZADA, "d0", TITLE, "390.00", shipping_fee=Decimal("0")),
             listing(Platform.LAZADA, "d1", TITLE, "391.00", shipping_fee=Decimal("0"))]
    later = [listing(Platform.ALIEXPRESS, f"c{i}", TITLE, f"{25 + i}.00", shipping_fee=Decimal("0")) for i in (1, 2, 3)]
    job = await run(settings.model_copy(update={"max_results_per_platform": 3}), fx, [
        FakeAdapter(Platform.SHOPEE, [], source=listing(Platform.SHOPEE, "100", TITLE, "380.00",
                                                       product_url=SOURCE_URL, shipping_fee=Decimal("0"))),
        FakeAdapter(Platform.LAZADA, first), FakeAdapter(Platform.ALIEXPRESS, later, delay=0.05),
    ])
    assert all(r.match.price_warning is None for r in job.results)
    assert next(r for r in job.results if r.is_best_deal).listing.product_id == "c0"

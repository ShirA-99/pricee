from app.config import Settings
from app.extraction.url_parser import parse_source_url
from app.schemas import InputType, JobState, Platform
from app.services.container import build_services


async def test_demo_mode_runs_full_pipeline(fx) -> None:
    settings = Settings(demo_mode=True, matcher="basic")
    services = build_services(settings, fx=fx)
    job = services.jobs.create(InputType.LINK)
    parsed = parse_source_url("https://shopee.com.my/product/1/2", settings.allowed_source_domains)
    await services.comparison.compare_link(job, parsed)

    assert job.state == JobState.COMPLETED
    assert {r.listing.platform for r in job.results} == set(Platform)
    assert all(r.listing.title.startswith("[DEMO]") for r in job.results)
    assert job.results[0].is_best_deal and job.results[0].listing.platform == Platform.TAOBAO
    # the unrelated Taobao earphone is ranked after every real match
    assert job.results[-1].match.low_confidence

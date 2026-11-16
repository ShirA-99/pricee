"""Home-page data: featured products from known listings, and savings found by comparisons."""

from collections import Counter
from decimal import Decimal

from app.extraction.url_parser import parse_source_url
from app.schemas import InputType, Platform
from app.services.container import build_services
from app.services.featured import listing_from_meta, pick_featured
from tests.conftest import FakeAdapter, listing


def meta(platform: str, n: int, category: str = "electronics", image: bool = True) -> dict:
    return {"platform": platform, "product_id": str(n), "title": f"item {n}", "category": category,
            "image_url": f"https://img/{n}.jpg" if image else None, "product_url": f"https://{platform}/{n}"}


ITEMS = ([meta("aliexpress", i) for i in range(10)] + [meta("lazada", 100 + i) for i in range(3)]
         + [meta("taobao", 200, "beauty"), meta("lazada", 300, image=False), meta("tiktok", 400)])


def test_featured_mixes_platforms_and_needs_images() -> None:
    picked = pick_featured(ITEMS, None, 6, seed="2026-11-16")
    platforms = Counter(p.platform for p in picked)
    # round-robin: AliExpress has plenty, so the 3 Lazada and 1 Taobao items with images aren't crowded out
    assert len(picked) == 6 and platforms == {Platform.ALIEXPRESS: 3, Platform.LAZADA: 2, Platform.TAOBAO: 1}
    assert all(p.image_url for p in picked)
    assert all(p.product_id != "400" for p in picked)  # unknown platform (TikTok) is ignored


def test_featured_category_filter_and_daily_mix() -> None:
    assert [p.product_id for p in pick_featured(ITEMS, "beauty", 6)] == ["200"]
    assert pick_featured(ITEMS, None, 4, seed="a") == pick_featured(ITEMS, None, 4, seed="a")


def test_listing_from_meta_without_price_is_not_ranked() -> None:
    listing_ = listing_from_meta(meta("aliexpress", 1))
    assert listing_.price == 0 and listing_.platform == Platform.ALIEXPRESS


async def run_link(services, settings) -> None:
    job = services.jobs.create(InputType.LINK)
    await services.comparison.compare_link(job, parse_source_url("https://shopee.com.my/product/1/100",
                                                                 settings.allowed_source_domains))
    return job


async def test_deal_recorded_when_best_deal_beats_the_link(settings, fx) -> None:
    title = "Anker PowerCore 10000mAh Power Bank"
    source = listing(Platform.SHOPEE, "100", title, "99.00", shipping_fee=Decimal("4.90"))
    cheaper = listing(Platform.LAZADA, "7", f"{title} Black", "79.00", shipping_fee=Decimal("4.90"))
    services = build_services(settings, fx=fx, adapters={
        Platform.SHOPEE: FakeAdapter(Platform.SHOPEE, [], source=source),
        Platform.LAZADA: FakeAdapter(Platform.LAZADA, [cheaper]),
    })
    await run_link(services, settings)
    [deal] = services.deals.recent()
    assert deal.best_platform == Platform.LAZADA and deal.source_platform == Platform.SHOPEE
    assert deal.saving_myr == Decimal("21.60")  # (99 − 79) × 1.08
    health = services.comparison.platform_health()
    assert health["lazada"]["last_state"] == "done" and health["taobao"]["connected"] is False


async def test_no_deal_when_the_link_is_already_cheapest(settings, fx) -> None:
    source = listing(Platform.SHOPEE, "100", "Anker PowerCore 10000mAh", "50.00", shipping_fee=Decimal("4.90"))
    services = build_services(settings, fx=fx, adapters={
        Platform.SHOPEE: FakeAdapter(Platform.SHOPEE, [], source=source),
        Platform.LAZADA: FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", "Anker PowerCore 10000mAh",
                                                                "90.00")]),
    })
    await run_link(services, settings)
    assert services.deals.recent() == []

"""Review insights and buying advice: review parsers on real (anonymised) responses, rules, the writer chain,
and the enrichment step after a comparison."""

import json
from decimal import Decimal
from pathlib import Path

from app.adapters.reviews import (
    from_listing,
    load_json,
    parse_aliexpress_reviews,
    parse_lazada_reviews,
    parse_shopee_reviews,
)
from app.ai import Enricher, rules
from app.ai.writers import parse_reply
from app.extraction.url_parser import parse_source_url
from app.schemas import InputType, Platform, Review, ReviewSet
from app.services.container import build_services
from tests.conftest import FakeAdapter, listing

FIXTURES = Path(__file__).parent / "fixtures"
TITLE = "Anker PowerCore 10000mAh Power Bank"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def item(platform: Platform = Platform.SHOPEE, **kw):
    return listing(platform, "1", TITLE, "99.00", rating=4.8, rating_count=79, **kw)


def test_shopee_reviews_have_distribution_and_texts() -> None:
    reviews = parse_shopee_reviews(load("shopee_reviews.json"), item())
    assert reviews.count == 79 and reviews.distribution == {5: 77, 4: 1, 3: 0, 2: 0, 1: 1}
    assert reviews.rating and 4.9 < reviews.rating <= 5
    assert len(reviews.reviews) == 6 and all(r.text for r in reviews.reviews)


def test_lazada_and_aliexpress_reviews() -> None:
    lazada = parse_lazada_reviews(load("lazada_reviews.json"), item(Platform.LAZADA))
    assert lazada.reviews and lazada.reviews[0].rating == 5 and lazada.count == 79  # count from the listing
    ali = parse_aliexpress_reviews(load("aliexpress_reviews.json"), item(Platform.ALIEXPRESS))
    assert ali.count == 3 and ali.distribution[5] == 3 and all(r.rating == 5 for r in ali.reviews)


def test_jsonp_bodies_are_read() -> None:
    assert load_json('mtopjsonp3({"ret":["SUCCESS"],"data":{}})') == {"ret": ["SUCCESS"], "data": {}}


def test_rule_review_insight_finds_praise_and_complaints() -> None:
    reviews = ReviewSet(platform=Platform.SHOPEE, product_id="1", rating=4.2, count=10,
                        distribution={5: 6, 4: 2, 3: 1, 2: 0, 1: 1},
                        reviews=[Review(rating=5, text="Great quality, fast delivery!"),
                                 Review(rating=5, text="Good quality and compact"),
                                 Review(rating=4, text="Quality ok, fast delivery"),
                                 Review(rating=1, text="Arrived broken, not working")])
    insight = rules.review_insight(reviews)
    assert insight.source == "rules" and "80%" in insight.summary
    assert "quality" in insight.pros and "fast delivery" in insight.pros and "defects" in insight.cons
    malay = rules.review_insight(reviews, "ms")
    assert "kualiti" in malay.pros and "ulasan" in malay.summary


async def comparison(settings, fx, adapters, enricher=None):
    services = build_services(settings, adapters={a.platform: a for a in adapters}, fx=fx)
    if enricher is not None:
        services.comparison._enricher = enricher  # noqa: SLF001 - swap in a test writer chain
    job = services.jobs.create(InputType.LINK)
    await services.comparison.compare_link(job, parse_source_url("https://shopee.com.my/product/1/100",
                                                                 settings.allowed_source_domains))
    return job


def adapters():
    source = listing(Platform.SHOPEE, "100", TITLE, "129.00", product_url="https://shopee.com.my/product/1/100",
                     shipping_fee=Decimal("4.90"), delivery_min_days=2, delivery_max_days=4)
    return [
        FakeAdapter(Platform.SHOPEE, [], source=source),
        FakeAdapter(Platform.LAZADA, [listing(Platform.LAZADA, "7", TITLE, "99.00", shipping_fee=Decimal("4.90"),
                                              delivery_min_days=7, delivery_max_days=10, rating=4.9,
                                              rating_count=500)]),
    ]


async def test_enrichment_adds_advice_and_review_insights(settings, fx) -> None:
    job = await comparison(settings, fx, adapters())
    assert job.enrichment == "done" and job.advice and job.advice.source == "rules"
    assert job.advice.pick_rank == 1 and "Lazada" in job.advice.headline
    assert any("less than your link" in p for p in job.advice.points)  # saving against the shopper's link
    assert any("sooner" in p for p in job.advice.points)  # the source delivers faster
    assert all(r.review_insight for r in job.results[:3])


class FakeWriter:
    name = "local"

    def __init__(self, reply) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    async def write(self, prompt: str):
        self.prompts.append(prompt)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


async def test_writer_rewords_but_rules_decide(settings, fx) -> None:
    writer = FakeWriter({"headline": "Lazada has the best total.", "points": ["You save on Lazada."],
                         "reviews": [{"rank": 1, "summary": "Buyers love it."}, {"rank": 99, "summary": "ignored"}]})
    job = await comparison(settings, fx, adapters(), Enricher([writer]))
    assert job.advice.source == "local" and job.advice.headline == "Lazada has the best total."
    assert job.advice.pick_rank == 1  # the pick still comes from the rules
    # no review texts were available, so the review summaries stay rule-based rather than guessed
    assert all(r.review_insight.source == "rules" for r in job.results[:2])
    assert "true_total_rm" in writer.prompts[0]


async def test_review_summaries_are_reworded_only_when_grounded(settings, fx) -> None:
    job = await comparison(settings, fx, adapters())
    texts = [Review(rating=5, text="Charges fast, good quality"), Review(rating=5, text="Compact and light"),
             Review(rating=4, text="Good value")]
    reviews = {1: ReviewSet(platform=Platform.LAZADA, product_id="7", rating=4.9, count=500, reviews=texts),
               2: ReviewSet(platform=Platform.SHOPEE, product_id="100", rating=4.9, count=500, reviews=texts)}
    writer = FakeWriter({"headline": "Lazada is cheapest.", "points": [],
                         "reviews": [{"rank": 1, "summary": "Buyers say it charges fast and feels solid."},
                                     {"rank": 2, "summary": "93% of 1200 buyers love it."}]})  # invented numbers
    _, insights = await Enricher([writer]).enrich(job, reviews, "en")
    assert insights[1].source == "local" and "charges fast" in insights[1].summary
    assert insights[2].source == "rules"


async def test_advice_with_invented_figures_is_rejected(settings, fx) -> None:
    job = await comparison(settings, fx, adapters())
    writer = FakeWriter({"headline": "Buy from Lazada for just RM49!", "points": [], "reviews": []})
    advice, _ = await Enricher([writer]).enrich(job, {}, "en")
    assert advice.source == "rules" and "49" not in advice.headline


async def test_failing_or_malformed_writers_fall_back_to_rules(settings, fx) -> None:
    job = await comparison(settings, fx, adapters(), Enricher([FakeWriter(RuntimeError("down")), FakeWriter(None)]))
    assert job.enrichment == "done" and job.advice.source == "rules"


def test_parse_reply_accepts_json_inside_text() -> None:
    assert parse_reply('Sure! {"headline": "Buy it", "points": [], "reviews": []} Thanks')["headline"] == "Buy it"
    assert parse_reply("no json here") is None and parse_reply('{"points": []}') is None


async def test_advice_and_insights_in_malay_and_chinese(settings, fx) -> None:
    job = await comparison(settings, fx, adapters())
    malay, chinese = rules.advice(job, "ms"), rules.advice(job, "zh")
    assert malay.headline.startswith("Beli dari Lazada") and "jumlah sebenar" in malay.headline
    assert chinese.headline.startswith("建议在 Lazada 购买") and "真实总价" in chinese.headline
    reviews = ReviewSet(platform=Platform.TAOBAO, product_id="1", rating=4.8, count=3,
                        distribution={5: 3, 4: 0, 3: 0, 2: 0, 1: 0},
                        reviews=[Review(rating=5, text="质量很好，发货快"), Review(rating=5, text="性价比高"),
                                 Review(rating=5, text="包装不错")])
    insight = rules.review_insight(reviews, "zh")
    assert "条评价" in insight.summary and "买家称赞" in insight.summary


async def test_local_writer_skips_instead_of_queueing() -> None:
    from app.ai.writers import LocalWriter

    writer = LocalWriter("unused")
    writer._model = object()  # noqa: SLF001 - pretend it is loaded
    async with writer._run_lock:  # noqa: SLF001 - another generation is running
        assert await writer.write("prompt") is None


def test_missing_review_texts_say_why() -> None:
    taobao = from_listing(listing(Platform.TAOBAO, "1", TITLE, "50.00", rating=4.8, rating_count=120))
    assert "Taobao shows ratings only" in rules.review_insight(taobao).summary
    slow = from_listing(listing(Platform.SHOPEE, "2", TITLE, "50.00", rating=4.9, rating_count=300), "not_read")
    assert "couldn't be read this time" in rules.review_insight(slow).summary
    assert "未能读取" in rules.review_insight(slow, "zh").summary


async def test_a_failed_review_read_is_marked_not_read(settings, fx) -> None:
    class SlowReviews(FakeAdapter):
        async def get_reviews(self, listing):
            raise TimeoutError

    source = listing(Platform.SHOPEE, "100", TITLE, "129.00", product_url="https://shopee.com.my/product/1/100",
                     shipping_fee=Decimal("4.90"), rating=4.9, rating_count=50)
    job = await comparison(settings, fx, [SlowReviews(Platform.SHOPEE, [], source=source)], enricher=Enricher([]))
    insight = next(r.review_insight for r in job.results if r.review_insight)
    assert "couldn't be read this time" in insight.summary

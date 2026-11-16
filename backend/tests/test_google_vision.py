import json
from pathlib import Path

import httpx

from app.visual.google_vision import GoogleVisionIdentifier, parse_web_detection

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "google_web_detection_sample.json").read_text("utf-8"))


def test_prefers_shop_page_titles_and_strips_site_names() -> None:
    found = parse_web_detection(FIXTURE, brands=["Anker", "Baseus"])
    assert found is not None
    assert found.name == "Anker Zolo Power Bank 10,000mAh 30W A1688"
    assert found.source == "shop page" and found.brand == "Anker"
    # Google's specific best guess comes next, then the other product pages
    assert found.alternatives[:2] == ["Anker Zolo Power Bank",
                                      "Anker Zolo Power Bank 10000mAh 30W Built-in USB-C Cable"]
    assert len(found.alternatives) == 3


def load_real(name: str) -> dict:
    return json.loads((Path(__file__).parent / "fixtures" / f"google_wd_{name}.json").read_text("utf-8"))


def test_real_response_with_agreeing_product_pages() -> None:
    """Three product pages agree on the item; listing pages and videos are not used as the name."""
    found = parse_web_detection(load_real("anker_25000"), brands=["Anker"])
    assert found is not None and found.source == "shop page" and found.brand == "Anker"
    assert "25,000Mah" in found.name and "Anker" in found.name
    assert not found.name.lower().startswith(("shop ", "buy "))
    assert any("165W" in alt for alt in found.alternatives)  # the exact model is offered as an alternative
    assert len({frozenset(a.lower().split()) for a in found.alternatives}) == len(found.alternatives)


def test_real_response_prefers_a_specific_best_guess_over_one_stray_page() -> None:
    found = parse_web_detection(load_real("anker_nano"), brands=["Anker"])
    assert found is not None and found.name == "Anker Powerbank Mini" and found.source == "label"
    assert "Anker 521 Magnetic Battery" in found.alternatives


def test_listing_titles_are_cleaned_and_videos_ignored() -> None:
    from app.visual.google_vision import _clean_page_title, page_kind

    assert page_kind("https://shopee.com.my/list/anker/power%20bank", "Buy anker power bank Online") == "listing"
    assert page_kind("https://www.youtube.com/watch?v=x", "Anker review") == "video"
    assert page_kind("https://shopee.ph/Laptop-Anker-Power-Bank-i.123.456", "Laptop Anker Power Bank") == "product"
    assert _clean_page_title("Buy anker power bank Online With Best Price, Nov 2026") == "anker power bank"
    assert _clean_page_title("Shop anker powerbank multi-port for Sale on Shopee Philippines") == \
        "anker powerbank multi-port"
    assert _clean_page_title("Anker Laptop Power Bank, 25,000Mah Charger With Triple ...") == \
        "Anker Laptop Power Bank, 25,000Mah Charger With Triple"


def test_falls_back_to_best_guess_label_and_entity() -> None:
    payload = {"responses": [{"webDetection": {
        "bestGuessLabels": [{"label": "wireless earbuds"}],
        "webEntities": [{"description": "Soundcore", "score": 0.9}],
    }}]}
    found = parse_web_detection(payload)
    assert found is not None and found.name == "Soundcore Wireless Earbuds" and found.source == "label"


def test_errors_and_empty_results_give_none() -> None:
    assert parse_web_detection({"responses": [{"error": {"code": 7, "message": "API key not valid"}}]}) is None
    assert parse_web_detection({"responses": [{"webDetection": {}}]}) is None
    assert parse_web_detection({}) is None


async def test_identify_sends_image_and_parses() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["key"] = request.url.params["key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=FIXTURE)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        found = await GoogleVisionIdentifier("test-key", client=client).identify(b"\xff\xd8\xffimage")
    assert found is not None and found.name.startswith("Anker Zolo")
    assert seen["key"] == "test-key"
    assert seen["body"]["requests"][0]["features"] == [{"type": "WEB_DETECTION", "maxResults": 10}]


async def test_identify_failure_returns_none() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(403))) as client:
        assert await GoogleVisionIdentifier("bad", client=client).identify(b"x") is None


def test_monthly_quota_counts_and_resets(tmp_path) -> None:
    from datetime import date

    from app.visual.google_vision import MonthlyQuota

    today = [date(2026, 11, 17)]
    quota = MonthlyQuota(tmp_path / "usage.json", limit=2, today=lambda: today[0])
    assert quota.take() and quota.take() and not quota.take()
    assert quota.used() == 2
    today[0] = date(2026, 12, 1)  # a new month starts from zero
    assert quota.used() == 0 and quota.take()


async def test_identify_skips_google_when_the_monthly_limit_is_reached(tmp_path) -> None:
    from app.visual.google_vision import MonthlyQuota

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=FIXTURE)

    quota = MonthlyQuota(tmp_path / "usage.json", limit=1)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    identifier = GoogleVisionIdentifier("k", client=client, quota=quota)
    assert await identifier.identify(b"img") is not None
    assert await identifier.identify(b"img") is None  # over the limit: local identification takes over
    assert len(calls) == 1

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
    assert found.alternatives[0] == "Anker Zolo Power Bank 10000mAh 30W Built-in USB-C Cable"
    assert len(found.alternatives) == 3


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

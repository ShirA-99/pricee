"""Stealth (app/adapters/stealth.py): only the "Headless" marker is removed; everything real is kept."""

from app.adapters import stealth

HEADLESS_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
               "HeadlessChrome/157.0.0.0 Safari/537.36")
HINTS = {
    "brands": [{"brand": "Not-A.Brand", "version": "99"}, {"brand": "HeadlessChrome", "version": "157"}],
    "fullVersionList": [{"brand": "HeadlessChrome", "version": "157.0.8103.79"}],
    "platform": "Windows", "platformVersion": "19.0.0", "architecture": "x86", "bitness": "64",
    "model": "", "mobile": False, "wow64": False,
}


def test_headless_marker_is_removed_from_user_agent_and_client_hints() -> None:
    override = stealth.user_agent_override(HEADLESS_UA, HINTS)
    assert override is not None
    assert "Headless" not in override["userAgent"] and "Chrome/157.0.0.0" in override["userAgent"]
    meta = override["userAgentMetadata"]
    assert meta["brands"] == [{"brand": "Not-A.Brand", "version": "99"}, {"brand": "Google Chrome", "version": "157"}]
    assert meta["fullVersionList"] == [{"brand": "Google Chrome", "version": "157.0.8103.79"}]
    assert (meta["platform"], meta["bitness"]) == ("Windows", "64")  # the real machine, unchanged
    assert override["acceptLanguage"] == "en-MY"


def test_client_hints_survive_when_only_the_string_says_headless() -> None:
    hints = {**HINTS, "brands": [{"brand": "Google Chrome", "version": "157"}]}
    override = stealth.user_agent_override(HEADLESS_UA, hints)
    assert override and override["userAgentMetadata"]["brands"] == hints["brands"]


def test_a_normal_chrome_is_left_alone() -> None:
    normal = HEADLESS_UA.replace("HeadlessChrome", "Chrome")
    hints = {**HINTS, "brands": [{"brand": "Google Chrome", "version": "157"}]}
    assert stealth.user_agent_override(normal, hints) is None

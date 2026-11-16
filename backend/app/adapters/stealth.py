"""Make Pricee's launched Chrome look like the ordinary Chrome it is, rather than an automated one.

Marketplaces (Shopee especially) score each visit on automation tell-tales and answer suspicious ones with a
verification check (error 90309999 / a /verify/ page). In launch mode Playwright leaves several of these:

- the `--enable-automation` switch, which sets `navigator.webdriver = true` and shows the info bar;
- Blink's AutomationControlled feature (also `navigator.webdriver`);
- in headless mode, "HeadlessChrome" in the user agent (and, on some builds, in the Sec-CH-UA client hints);
- in headless mode, an 800x600 screen that is smaller than the window (fixed in browser.launch_profile).

This module removes them, and nothing else. It deliberately injects no JavaScript patches: today's Chrome
(new headless included) already matches a normal window on `window.chrome`, permissions, plugins and languages,
and patched functions are themselves detectable. Version, platform, GPU and time zone stay the real ones, so
the visit stays consistent with the browser that actually makes it. Attach mode (scripts/start_chrome.py)
needs none of this: that Chrome is started without automation switches.
"""

import logging
from typing import Any

from playwright.async_api import BrowserContext, Page

log = logging.getLogger(__name__)

LAUNCH_ARGS = ["--disable-blink-features=AutomationControlled"]
IGNORE_DEFAULT_ARGS = ["--enable-automation"]

# navigator.userAgentData only exists in secure contexts, so the probe tab loads a stand-in https page that is
# answered locally (it never reaches the network).
PROBE_URL = "https://probe.pricee.invalid/"

ACCEPT_LANGUAGE = "en-MY"  # what Playwright sets for locale="en-MY"; a normal window reports the same
_HINTS = ["architecture", "bitness", "model", "platformVersion", "fullVersionList", "wow64"]


def _unheadless(text: str) -> str:
    return text.replace("HeadlessChrome", "Chrome")


def _brands(entries: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{"brand": "Google Chrome" if e["brand"] == "HeadlessChrome" else e["brand"], "version": e["version"]}
            for e in entries]


def user_agent_override(user_agent: str, hints: dict[str, Any] | None) -> dict[str, Any] | None:
    """CDP Emulation.setUserAgentOverride parameters that drop "Headless", or None when there's nothing to fix.

    The client hints (Sec-CH-UA headers and navigator.userAgentData) are overridden together with the user agent
    string: overriding the string alone would make Chrome send no client hints at all, which is a tell itself.
    """
    brand_names = {b.get("brand") for b in (hints or {}).get("brands", [])}
    if "HeadlessChrome" not in user_agent and "HeadlessChrome" not in brand_names:
        return None
    override: dict[str, Any] = {"userAgent": _unheadless(user_agent), "acceptLanguage": ACCEPT_LANGUAGE}
    if hints:
        override["userAgentMetadata"] = {
            "brands": _brands(hints.get("brands", [])),
            "fullVersionList": _brands(hints.get("fullVersionList", [])),
            "platform": hints.get("platform", ""),
            "platformVersion": hints.get("platformVersion", ""),
            "architecture": hints.get("architecture", ""),
            "model": hints.get("model", ""),
            "mobile": bool(hints.get("mobile", False)),
            "bitness": hints.get("bitness", ""),
            "wow64": bool(hints.get("wow64", False)),
        }
    return override


async def prepare_context(context: BrowserContext) -> dict[str, Any] | None:
    """Work out the user-agent fix this browser needs (None when it already reports a normal Chrome)."""
    probe = await context.new_page()
    try:
        await probe.route(PROBE_URL, lambda route: route.fulfill(body="<!doctype html><title>probe</title>",
                                                                 content_type="text/html"))
        await probe.goto(PROBE_URL)
        user_agent: str = await probe.evaluate("navigator.userAgent")
        hints = await probe.evaluate(
            "(h) => navigator.userAgentData ? navigator.userAgentData.getHighEntropyValues(h) : null", _HINTS)
    finally:
        await probe.close()
    override = user_agent_override(user_agent, hints)
    if override:
        log.info("Stealth: presenting the headless browser as %s", override["userAgent"])
    return override


async def prepare_page(context: BrowserContext, page: Page, override: dict[str, Any] | None) -> None:
    """Apply the user-agent fix to one tab, before its first navigation."""
    if not override:
        return
    session = await context.new_cdp_session(page)
    await session.send("Network.setUserAgentOverride", override)

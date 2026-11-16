"""The browser driver: patchright when installed, otherwise Playwright.

patchright is a drop-in build of Playwright that marketplaces can't spot from inside the page. Plain Playwright
turns on the CDP Runtime domain in every tab it controls, and page scripts can notice that (an object logged
to the console gets inspected by DevTools). Shopee does, and answers with a verification check even in the
hand-started, logged-in Chrome of attach mode. patchright runs its evaluations in an isolated world instead and
never enables Runtime on the page.

Import every Playwright name from here, never from playwright directly: the two packages have separate
classes, so an `except TimeoutError` from the other package would never match.

Set PRICEE_BROWSER_DRIVER=playwright to use plain Playwright even when patchright is installed.
"""

import os

try:
    if os.environ.get("PRICEE_BROWSER_DRIVER", "").lower() == "playwright":
        raise ImportError("plain Playwright requested")
    from patchright.async_api import (
        Browser,
        BrowserContext,
        Page,
        Playwright,
        Route,
        async_playwright,
    )
    from patchright.async_api import TimeoutError as DriverTimeout

    DRIVER = "patchright"
except ImportError:  # pragma: no cover - depends on what's installed
    from playwright.async_api import (  # type: ignore[assignment]
        Browser,
        BrowserContext,
        Page,
        Playwright,
        Route,
        async_playwright,
    )
    from playwright.async_api import TimeoutError as DriverTimeout  # type: ignore[assignment]

    DRIVER = "playwright"

from typing import Any  # noqa: E402


async def evaluate_in_page(page: Page, expression: str, arg: Any = None) -> Any:
    """Evaluate where the page's own scripts live, to read variables they set (e.g. `window._dida_config_`).

    patchright evaluates in an isolated world by default, which sees the DOM but not the page's JavaScript
    variables; Playwright always uses the page's world.
    """
    if DRIVER == "patchright":
        return await page.evaluate(expression, arg, isolated_context=False)
    return await page.evaluate(expression, arg)


__all__ = ["DRIVER", "Browser", "BrowserContext", "DriverTimeout", "Page", "Playwright", "Route", "async_playwright",
           "evaluate_in_page"]

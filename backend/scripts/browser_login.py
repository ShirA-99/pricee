"""One-time manual login for marketplaces that require a session (Shopee, Taobao, TikTok).

Opens your installed Google Chrome, visibly, on Pricee's own profile (not your everyday Chrome profile).
Log in yourself on each tab (use spare accounts), solve any CAPTCHA, then close the window; the session
stays in the profile. Pricee never sees or stores the password. Stop the backend first: a profile can
only be open in one place at a time.

    python scripts/browser_login.py            # all sites
    python scripts/browser_login.py shopee     # just one
"""

import asyncio
import sys

from playwright.async_api import async_playwright

from app.adapters.browser import REGION_COOKIES, launch_profile
from app.config import settings

LOGIN_PAGES = {
    "shopee": "https://shopee.com.my/buyer/login",
    "taobao": "https://login.taobao.com/",
    "tiktok": "https://www.tiktok.com/login",
}


async def main(sites: list[str]) -> None:
    profile = settings.browser_profile_dir
    async with async_playwright() as p:
        context = await launch_profile(p, profile, headless=False, channel=settings.browser_channel or None)
        await context.add_cookies(REGION_COOKIES)
        closed = asyncio.Event()
        context.on("close", lambda _: closed.set())
        first = context.pages[0] if context.pages else await context.new_page()
        for i, site in enumerate(sites):
            page = first if i == 0 else await context.new_page()
            await page.goto(LOGIN_PAGES[site])
        print(f"Log in on: {', '.join(sites)}. Close the browser window when you're done.", flush=True)
        await closed.wait()
    print(f"Session saved in {profile.resolve()}")


if __name__ == "__main__":
    chosen = sys.argv[1:] or list(LOGIN_PAGES)
    unknown = set(chosen) - LOGIN_PAGES.keys()
    if unknown:
        sys.exit(f"Unknown site(s): {', '.join(unknown)}. Choose from {', '.join(LOGIN_PAGES)}.")
    asyncio.run(main(chosen))

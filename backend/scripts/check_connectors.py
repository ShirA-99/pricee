"""Connector canary: one paced live search per marketplace, to spot a site change or a check before a demo.

    .venv/Scripts/python.exe scripts/check_connectors.py ["search words"]

Runs through the same governor as the app (one request per marketplace, spaced out), so it is as polite
as normal use. Uses the attached Pricee Chrome when PRICEE_BROWSER_CDP_URL is set (or --attach).
Exit code 0 when every marketplace answered live.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.base import AdapterError, SearchQuery, StaleResults  # noqa: E402
from app.config import Settings  # noqa: E402
from app.services.container import build_services  # noqa: E402

FIELDS = ("price", "image_url", "seller", "shipping_fee", "original_price")


def coverage(listings) -> str:
    if not listings:
        return "-"
    parts = []
    for field in FIELDS:
        have = sum(getattr(item, field) not in (None, "", []) for item in listings)
        parts.append(f"{field.replace('_url', '').replace('_', ' ')} {have}/{len(listings)}")
    return ", ".join(parts)


async def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    words = args[0] if args else "anker power bank 10000mah"
    if "--attach" in sys.argv and not os.environ.get("PRICEE_BROWSER_CDP_URL"):
        os.environ["PRICEE_BROWSER_CDP_URL"] = "http://127.0.0.1:9222"
    settings = Settings(matcher="basic")
    services = build_services(settings)
    ok = True
    print(f"Searching for {words!r} (browser: {'attached Chrome' if settings.browser_cdp_url else 'launched'})\n")
    try:
        for platform, adapter in services.comparison._adapters.items():  # noqa: SLF001 - diagnostic script
            start = time.perf_counter()
            try:
                listings = await adapter.search(SearchQuery(words, limit=5, refresh=True))
                outcome = f"live, {len(listings)} results"
            except StaleResults as stale:
                listings, ok = stale.listings, False
                outcome = f"SAVED results only ({stale.reason})"
            except AdapterError as exc:
                listings, ok = [], False
                outcome = f"{exc.kind.upper()}: {exc}"
            except Exception as exc:  # noqa: BLE001
                listings, ok = [], False
                outcome = f"ERROR: {type(exc).__name__}: {exc}"
            took = time.perf_counter() - start
            print(f"{platform.value:<11} {took:5.1f}s  {outcome}")
            print(f"{'':<19}{coverage(listings)}")
        health = services.comparison.platform_health()
        waiting = [p for p, h in health.items() if h.get("needs_check")]
        if waiting:
            print(f"\nWaiting for a check: {', '.join(waiting)} (solve it in the Pricee Chrome window)")
    finally:
        await services.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

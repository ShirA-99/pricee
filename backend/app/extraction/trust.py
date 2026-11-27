"""Trust and delivery details shared by the connectors: sold counts, Malaysian locations, delivery days."""

import math
import re
from datetime import UTC, datetime

from app.schemas import Platform

_COUNT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(k|千|万|w|m)?\s*\+?", re.IGNORECASE)
_SCALE = {"k": 1_000, "千": 1_000, "万": 10_000, "w": 10_000, "m": 1_000_000}

MALAYSIA = ("selangor", "kuala lumpur", "w.p.", "wp ", "putrajaya", "labuan", "penang", "pulau pinang", "johor",
            "perak", "kedah", "kelantan", "melaka", "malacca", "negeri sembilan", "pahang", "perlis", "sabah",
            "sarawak", "terengganu", "malaysia")

# Delivery estimates by route, in days (min, max), when the marketplace doesn't show one.
LOCAL_DAYS = (2, 5)
# Taobao: to a forwarder in China, then on to Malaysia
OVERSEAS_DAYS = {Platform.SHOPEE: (7, 14), Platform.LAZADA: (7, 14), Platform.TIKTOK: (7, 14),
                 Platform.ALIEXPRESS: (7, 15), Platform.TAOBAO: (10, 20)}
CHOICE_DAYS = (5, 10)  # AliExpress Choice


def parse_count(text: str | int | None) -> int | None:
    """'643 sold' → 643, '1.2K sold' → 1200, '300+人付款' → 300, '1万+人付款' → 10000."""
    if text is None or text == "":
        return None
    if isinstance(text, int):
        return text
    match = _COUNT.search(str(text).replace(",", ""))
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    return int(value * _SCALE.get((match.group(2) or "").lower(), 1))


def in_malaysia(location: str | None) -> bool | None:
    if not location:
        return None
    lowered = f"{location.lower()} "
    return any(place in lowered for place in MALAYSIA)


def delivery_days(platform: Platform, local: bool | None, choice: bool = False) -> tuple[int, int]:
    if local:
        return LOCAL_DAYS
    if choice:
        return CHOICE_DAYS
    return OVERSEAS_DAYS.get(platform, (7, 14))


def days_until(timestamp: int | None, now: datetime | None = None) -> int | None:
    """Whole days from now until a delivery timestamp (seconds), at least 1."""
    if not timestamp:
        return None
    now = now or datetime.now(UTC)
    return max(1, math.ceil((timestamp - now.timestamp()) / 86400))

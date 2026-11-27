"""Hand check of the basket plans (final report, TC-23).

Recomputes, without the app's code, the plans for the basket saved by report_shots.py (assets/live/basket.json):
the cheapest strong match for every product, and one plan per marketplace that has a strong match for every product,
with shipping paid once per seller on a marketplace (the highest fee kept). Prints each plan's total so it can be
compared with the Basket page (assets/live/basket_page.txt).

    ..\\..\\backend\\.venv\\Scripts\\python.exe basket_check.py
"""

import json
from pathlib import Path

LIVE = Path(__file__).parent / "assets" / "live"


def total(choices: list[dict]) -> tuple[int, int]:
    """Sum of true totals in sen, minus shipping waived for repeat orders from the same seller."""
    by_seller: dict[str, list[dict]] = {}
    for o in choices:
        if o.get("seller"):
            by_seller.setdefault(f"{o['platform']}:{o['seller'].lower()}", []).append(o)
    waived = sum(sum(o["shippingSen"] for o in group) - max(o["shippingSen"] for o in group)
                 for group in by_seller.values() if len(group) > 1)
    return sum(o["totalSen"] for o in choices) - waived, waived


def main() -> None:
    items = [i for i in json.loads((LIVE / "basket.json").read_text(encoding="utf-8")) if i["options"]]
    plans = {"Cheapest overall": [min(i["options"], key=lambda o: o["totalSen"]) for i in items]}
    for platform in sorted({o["platform"] for i in items for o in i["options"]}):
        here = [[o for o in i["options"] if o["platform"] == platform] for i in items]
        if all(here):
            plans[f"Everything from {platform}"] = [min(h, key=lambda o: o["totalSen"]) for h in here]
    page = (LIVE / "basket_page.txt").read_text(encoding="utf-8")
    for name, choices in sorted(plans.items(), key=lambda kv: total(kv[1])[0]):
        sen, waived = total(choices)
        shown = f"RM{sen / 100:,.2f}"
        lines = "; ".join(f"{o['platform']} RM{o['totalSen'] / 100:.2f}" for o in choices)
        print(f"{name}: {shown} (shipping waived RM{waived / 100:.2f}) = {lines}; on the page: {shown in page}")


if __name__ == "__main__":
    main()

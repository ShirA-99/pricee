"""Independent recalculation of every ranked result of the live session (final report, Section 6.2.2, NFR-13).

Reads the jobs saved by live_session.py (assets/live/job_*.json) and recomputes each true total by hand from the
raw listing fields, with the formula of Section 5.4.1 and without importing the backend:

    true total = item price - discount - shop voucher + SST + shipping, every component rounded to RM0.01 first

Shipping stated by the listing is converted at the listing's exchange rate; an estimated fee (from the rule table)
is taken as an input. Writes assets/live/landed_cost_check.json with the counts and a sample of three listings per
marketplace (covering vouchers, large discounts, CNY conversion and stated and estimated shipping).

    ..\\..\\backend\\.venv\\Scripts\\python.exe landed_cost_check.py
"""

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

LIVE = Path(__file__).parent / "assets" / "live"
CENT = Decimal("0.01")
SST = Decimal("0.08")


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def d(value) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def recalc(result: dict) -> dict:
    listing, cost = result["listing"], result["landed_cost"]
    fx = d((cost.get("fx") or {}).get("rate")) or Decimal(1)
    price = d(listing["price"])
    original = d(listing.get("original_price")) or price
    vouchers = [d(v["amount"]) for v in listing.get("shop_vouchers") or [] if price >= d(v["min_spend"])]
    voucher = max(vouchers, default=Decimal(0))
    item = cents(max(original, price) * fx)
    sale = cents(price * fx)
    discount = item - sale
    voucher_myr = min(cents(voucher * fx), sale)
    after = sale - voucher_myr
    sst = cents(after * SST)
    stated = d(listing.get("shipping_fee"))
    shipping = cents(stated * fx) if stated is not None else d(cost["shipping_myr"])
    hand = after + sst + shipping
    system = d(cost["total_myr"])
    return {"platform": listing["platform"], "cur": listing["currency"], "price": str(price),
            "orig": str(original), "voucher": str(voucher), "fx": str(fx), "ship": str(shipping),
            "est": stated is None, "item": str(item), "disc": str(discount), "vou": str(voucher_myr),
            "after": str(after), "sst": str(sst), "hand": str(hand), "system": str(system), "ok": hand == system,
            "title": listing["title"][:70]}


def main() -> None:
    rows = []
    for path in sorted(LIVE.glob("job_*.json")):
        job = json.loads(path.read_text(encoding="utf-8"))
        for result in job.get("results", []):
            rows.append({"job": path.stem[4:], **recalc(result)})
    sample = []
    for platform in ("shopee", "lazada", "tiktok", "taobao", "aliexpress"):
        mine = [r for r in rows if r["platform"] == platform]
        picks: list[dict] = []
        same = lambda r: any((r["price"], r["orig"], r["ship"]) == (p["price"], p["orig"], p["ship"]) for p in picks)  # noqa: E731
        for choose in (lambda r: Decimal(r["vou"]) > 0,                       # a voucher applied
                       lambda r: r["cur"] != "MYR",                            # a currency conversion
                       lambda r: not r["est"],                                  # stated shipping
                       lambda r: r["est"]):                                     # estimated shipping
            pool = [r for r in mine if choose(r) and not same(r)]
            if pool and len(picks) < 3:
                picks.append(max(pool, key=lambda r: Decimal(r["disc"])))
        for r in sorted(mine, key=lambda r: -Decimal(r["disc"])):              # then the largest discounts
            if len(picks) < 3 and not same(r):
                picks.append(r)
        sample += picks
    out = {"checked_all": len(rows), "mismatches_all": sum(not r["ok"] for r in rows),
           "by_platform": {p: sum(r["platform"] == p for r in rows)
                           for p in ("shopee", "lazada", "tiktok", "taobao", "aliexpress")},
           "mismatches": [r for r in rows if not r["ok"]], "sample": sample}
    (LIVE / "landed_cost_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "sample"}, ensure_ascii=False))


if __name__ == "__main__":
    main()

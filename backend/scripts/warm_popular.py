"""Compare every 'Popular to compare' product once, through the running backend, before a demo.

    .venv/Scripts/python.exe scripts/warm_popular.py            # all 24 products
    .venv/Scripts/python.exe scripts/warm_popular.py beauty     # one category

Each finished name search fills the home page card (photo, lowest true total) and the one-hour listing cache, so
tapping a card in the next hour opens its results at once. Searches run one at a time with a pause between them,
and the run stops if a marketplace asks for a verification check or reaches its hourly limit: complete the check
in Pricee's Chrome, then run the script again (finished products are answered from the cache).
"""

import sys
import time

import httpx

from app.services.popular import POPULAR

API = "http://127.0.0.1:8000/api"
PAUSE_SECONDS = 8  # between products, so no marketplace sees a burst


def compare(client: httpx.Client, name: str) -> dict:
    job_id = client.post(f"{API}/compare/text", json={"query": name}).json()["job_id"]
    for _ in range(120):
        job = client.get(f"{API}/compare/{job_id}").json()
        if job["state"] in ("completed", "failed"):
            return job
        time.sleep(1)
    return job


def main(category: str | None) -> None:
    products = [name for name, cat in POPULAR if not category or cat == category]
    with httpx.Client(timeout=30) as client:
        client.get(f"{API}/health").raise_for_status()
        for i, name in enumerate(products, 1):
            started = time.monotonic()
            job = compare(client, name)
            best = next((r for r in job["results"] if r["is_best_deal"]), None)
            problems = {p: s["message"] or s["state"] for p, s in job["platforms"].items()
                        if s["state"] in ("failed", "timeout") or s.get("needs_check")}
            summary = (f"RM{best['landed_cost']['total_myr']} on {best['listing']['platform']}" if best
                       else "no strong match (not shown on the home page)")
            print(f"[{i}/{len(products)}] {name}: {len(job['results'])} results, {summary}, "
                  f"{time.monotonic() - started:.1f} s" + (f" | problems: {problems}" if problems else ""), flush=True)
            blocked = any(s.get("needs_check") or "hourly limit" in (s["message"] or "").lower()
                          for s in job["platforms"].values())
            if blocked:
                print("Stopping: a marketplace needs a person to complete a check in Pricee's Chrome, or has "
                      "reached its hourly limit. Run this again afterwards.", flush=True)
                return
            if i < len(products):
                time.sleep(PAUSE_SECONDS)
        print("Done.", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

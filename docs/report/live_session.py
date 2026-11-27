"""Timed live comparisons through the running backend (final report, Chapter 6 performance evidence).

One comparison at a time, paced, against http://127.0.0.1:8000 with refresh=true (no cache), covering the four
in-scope categories plus one Shopee link, one TikTok Shop link and one photo search, across all five marketplaces.
After a comparison completes, the script keeps polling until the enrichment step (review insights for the top 3 and
the buying advice) finishes, and records when it did and which writer produced the advice. Each job's final JSON and
its timings are saved to assets/live/ so the report's figures can be checked.

Run with the backend attached to the logged-in Pricee Chrome:
    .venv\\Scripts\\python.exe live_session.py
"""

import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

HERE = Path(__file__).parent
OUT = HERE / "assets" / "live"
API = "http://127.0.0.1:8000/api"
PHOTO = HERE.parents[0] / "poster" / "assets" / "sample-photo.jpg"
PAUSE_SECONDS = 40  # between comparisons, so no marketplace sees a burst

QUERIES = [
    ("electronics", "anker power bank 10000mah"),
    ("electronics", "logitech mx master 3s mouse"),
    ("electronics", "baseus 65w gan charger"),
    ("fashion", "crocs classic clog"),
    ("fashion", "casio f-91w watch"),
    ("household", "philips air fryer"),
    ("household", "lock&lock water bottle 1l"),
    ("beauty", "cosrx advanced snail 96 mucin power essence 100ml"),
    ("beauty", "cetaphil gentle skin cleanser 500ml"),
]


def run(client: httpx.Client, label: str, start: callable) -> dict:
    t0 = time.perf_counter()
    job_id = start().json()["job_id"]
    first_result = None
    while True:
        job = client.get(f"{API}/compare/{job_id}").json()
        now = time.perf_counter() - t0
        if first_result is None and job.get("results"):
            first_result = now
        if job["state"] in ("completed", "failed"):
            break
        time.sleep(0.25)
    total = time.perf_counter() - t0
    enriched = None
    while job["state"] == "completed" and job.get("enrichment") == "pending" and time.perf_counter() - t0 < 200:
        time.sleep(1)
        job = client.get(f"{API}/compare/{job_id}").json()
    if job.get("enrichment") in ("done", "skipped"):
        enriched = time.perf_counter() - t0
    insights = [r["review_insight"] for r in job["results"] if r.get("review_insight")]
    best = next((r for r in job["results"] if r["is_best_deal"]), None)
    record = {
        "label": label,
        "seconds_total": round(total, 2),
        "seconds_first_result": round(first_result, 2) if first_result is not None else None,
        "state": job["state"],
        "results": len(job["results"]),
        "platforms": {p: {"state": s["state"], "count": s["result_count"], "message": s["message"]}
                      for p, s in job["platforms"].items()},
        "best_deal": None if best is None else {
            "platform": best["listing"]["platform"], "title": best["listing"]["title"],
            "total_myr": best["landed_cost"]["total_myr"], "confidence": best["match"]["confidence"]},
        "warnings": job["warnings"],
        "price_warnings": sum(1 for r in job["results"] if r["match"].get("price_warning")),
        "enrichment": job.get("enrichment"),
        "seconds_enriched": round(enriched, 2) if enriched is not None else None,
        "advice_source": (job.get("advice") or {}).get("source"),
        "insight_sources": [i["source"] for i in insights],
        "insight_review_counts": [i.get("sample_size") for i in insights],
    }
    slug = "".join(ch if ch.isalnum() else "_" for ch in label)[:50]
    (OUT / f"job_{slug}.json").write_text(json.dumps(job, indent=2), encoding="utf-8")
    print(json.dumps(record), flush=True)
    return record


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    shopee_link = None
    tiktok_link = None
    with httpx.Client(timeout=60) as client:
        for i, (category, query) in enumerate(QUERIES):
            if i:
                time.sleep(PAUSE_SECONDS)
            rec = run(client, f"text:{category}:{query}",
                      lambda q=query: client.post(f"{API}/compare/text", json={"query": q, "refresh": True}))
            rec["category"] = category
            records.append(rec)
            if shopee_link is None:
                job = json.loads((OUT / f"job_{''.join(c if c.isalnum() else '_' for c in rec['label'])[:50]}.json")
                                 .read_text(encoding="utf-8"))
                shopee_link = next((r["listing"]["product_url"] for r in job["results"]
                                    if r["listing"]["platform"] == "shopee"), None)
            if tiktok_link is None:
                job = json.loads((OUT / f"job_{''.join(c if c.isalnum() else '_' for c in rec['label'])[:50]}.json")
                                 .read_text(encoding="utf-8"))
                tiktok_link = next((r["listing"]["product_url"] for r in job["results"]
                                    if r["listing"]["platform"] == "tiktok"), None)
        if shopee_link:
            time.sleep(PAUSE_SECONDS)
            rec = run(client, "link:shopee",
                      lambda: client.post(f"{API}/compare/link", json={"url": shopee_link, "refresh": True}))
            rec["url"] = shopee_link
            records.append(rec)
        if tiktok_link:
            time.sleep(PAUSE_SECONDS)
            rec = run(client, "link:tiktok",
                      lambda: client.post(f"{API}/compare/link", json={"url": tiktok_link, "refresh": True}))
            rec["url"] = tiktok_link
            records.append(rec)
        if PHOTO.is_file():
            time.sleep(PAUSE_SECONDS)
            rec = run(client, "photo:sample",
                      lambda: client.post(f"{API}/compare/image", params={"refresh": "true"},
                                          files={"file": ("sample-photo.jpg", PHOTO.read_bytes(), "image/jpeg")}))
            records.append(rec)

    totals = [r["seconds_total"] for r in records if r["state"] == "completed"]
    firsts = [r["seconds_first_result"] for r in records if r["seconds_first_result"] is not None]
    summary = {
        "run_at": datetime.now(UTC).isoformat(),
        "comparisons": len(records),
        "completed": len(totals),
        "median_total_s": round(statistics.median(totals), 2) if totals else None,
        "max_total_s": max(totals) if totals else None,
        "min_total_s": min(totals) if totals else None,
        "median_first_result_s": round(statistics.median(firsts), 2) if firsts else None,
        "median_enriched_s": round(statistics.median(enr), 2) if (enr := [r["seconds_enriched"] for r in records
                                                                          if r["seconds_enriched"]]) else None,
        "best_deal_platforms": {p: sum(1 for r in records if (r["best_deal"] or {}).get("platform") == p)
                                for p in ("shopee", "lazada", "tiktok", "taobao", "aliexpress")},
        "tiktok_results": sum(r["platforms"].get("tiktok", {}).get("count") or 0 for r in records),
        "advice_sources": {s: sum(1 for r in records if r["advice_source"] == s) for s in ("claude", "local", "rules")},
        "records": records,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k != "records"}), flush=True)


if __name__ == "__main__":
    sys.exit(main())

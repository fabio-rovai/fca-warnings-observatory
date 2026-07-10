#!/usr/bin/env python3
"""Build a monthly time series and summary from the scraped FCA warnings.

Input: warnings_raw.jsonl (one record per live FCA unauthorised-firm warning
page, each carrying a machine-readable publication date and a clone flag).
Output: a monthly time series of warnings published, split by clone vs
non-clone, plus a summary. This turns the FCA's live warning list, which shows
only the current set with no history, into an observable published-over-time
signal.

Contains public data from the FCA warning list, used for research.
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "warnings_raw.jsonl"
TS_OUT = ROOT / "data" / "warnings_monthly.csv"
SUMMARY = ROOT / "data" / "summary.json"


def main() -> None:
    rows = [json.loads(l) for l in SRC.open()]
    ok = [r for r in rows if r.get("published") and not r.get("error")]
    monthly = defaultdict(lambda: {"total": 0, "clone": 0})
    yearly = Counter()
    clone_total = 0
    for r in ok:
        month = r["published"][:7]          # YYYY-MM
        monthly[month]["total"] += 1
        if r.get("is_clone"):
            monthly[month]["clone"] += 1
            clone_total += 1
        yearly[r["published"][:4]] += 1

    with TS_OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "warnings_published", "clone_warnings", "clone_share"])
        for m in sorted(monthly):
            d = monthly[m]
            share = round(d["clone"] / d["total"], 4) if d["total"] else 0
            w.writerow([m, d["total"], d["clone"], share])

    summary = {
        "meta": {
            "source": "FCA Warning List (www.fca.org.uk/news/warnings, via public sitemap)",
            "source_url": "https://www.fca.org.uk/consumers/warning-list-unauthorised-firms",
            "note": "Each record is a currently-live FCA warning page. Publication dates are read from each page's article:published_time. This is the live set observed on the scrape date, not a historical archive of withdrawn warnings.",
            "records_total": len(rows),
            "records_dated": len(ok),
        },
        "clone_warnings": clone_total,
        "clone_share_overall": round(clone_total / len(ok), 4) if ok else 0,
        "by_year": dict(sorted(yearly.items())),
        "months_covered": len(monthly),
        "first_month": min(monthly) if monthly else None,
        "last_month": max(monthly) if monthly else None,
    }
    SUMMARY.write_text(json.dumps(summary, indent=2))
    print(f"{len(ok)} dated warnings, {summary['clone_share_overall']*100:.1f}% clone firms")
    print(f"months: {summary['first_month']} to {summary['last_month']}")
    peak_year = max(yearly.items(), key=lambda kv: kv[1])
    print(f"peak year: {peak_year[0]} ({peak_year[1]} warnings)")


if __name__ == "__main__":
    main()

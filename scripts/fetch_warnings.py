#!/usr/bin/env python3
"""Fetch every live FCA unauthorised-firm warning page and extract structured metadata.

Source: the FCA's public sitemap (www.fca.org.uk/sitemap-main.xml), which lists
every live page under /news/warnings/. Each page carries machine-readable
publication metadata (article:published_time). Polite crawl: identified
User-Agent, capped concurrency, resume support.

FCA website content is reproduced here as factual metadata (URL, title, dates)
for research purposes; the underlying pages remain the authoritative record.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
URLS = ROOT / "data" / "warning_urls.txt"
OUT = ROOT / "data" / "warnings_raw.jsonl"
WORKERS = 6
UA = "fca-warnings-observatory/0.1 (open research dataset; contact: fabio@thetesseractacademy.com)"

META_RE = {
    "published": re.compile(r'article:published_time" content="([^"]+)"'),
    "modified": re.compile(r'article:modified_time" content="([^"]+)"'),
    "title": re.compile(r"<title>([^<]*)</title>"),
    "h1": re.compile(r"<h1[^>]*>(.*?)</h1>", re.S),
}
TAG_RE = re.compile(r"<[^>]+>")


def fetch_one(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
    except Exception as e:
        return {"url": url, "error": str(e)[:200]}
    rec = {"url": url, "slug": url.rsplit("/", 1)[-1]}
    for key, rx in META_RE.items():
        m = rx.search(html)
        rec[key] = TAG_RE.sub("", m.group(1)).strip() if m else None
    # Body signals, matched on the page text
    text = TAG_RE.sub(" ", html)
    rec["is_clone"] = bool(re.search(r"\bclone\b", (rec.get("title") or "") + " " + (rec.get("h1") or ""), re.I)) or "clone firm" in text.lower()
    return rec


def main():
    urls = [u.strip() for u in URLS.open() if u.strip()]
    done = set()
    if OUT.exists():
        for line in OUT.open():
            try:
                done.add(json.loads(line)["url"])
            except Exception:
                pass
    todo = [u for u in urls if u not in done]
    print(f"{len(todo)} to fetch ({len(done)} already done)")
    out = OUT.open("a")
    t0 = time.time()
    n = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {ex.submit(fetch_one, u): u for u in todo}
        for fut in as_completed(futures):
            rec = fut.result()
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            if n % 500 == 0:
                out.flush()
                rate = n / (time.time() - t0)
                print(f"{n}/{len(todo)} ({rate:.1f}/s, eta {(len(todo)-n)/rate/60:.0f}m)")
    out.close()
    print(f"done: {n} fetched")


if __name__ == "__main__":
    main()

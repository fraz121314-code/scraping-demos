"""Demo A: e-commerce price monitor. One command: python scrape.py

Crawls every page of the categories in input/categories.txt, writes out/data.csv
(sku,title,price,currency,in_stock,url), out/rejects.csv, out/report.json and out/diff.csv
against the newest file in snapshots/, saves this run as a new snapshot, and rebuilds site/.
"""
import argparse
import json
import logging
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from selectolax.lexbor import LexborHTMLParser

from build_site import build_site
from scraper.crawl import crawl
from scraper.diff import diff_rows, latest_snapshot, load_rows, write_diff
from scraper.fetch import PoliteClient
from scraper.models import Row
from scraper.output import write_outputs, write_report
from scraper.parse import parse_listing, parse_upc

HERE = Path(__file__).resolve().parent


def read_lines(path: Path) -> list[str]:
    lines = (s.strip() for s in path.read_text(encoding="utf-8").splitlines())
    return [s for s in lines if s and not s.startswith("#")]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # crawl() already logs one line per page
    ap = argparse.ArgumentParser(description="Demo A: e-commerce price monitor")
    ap.add_argument("--input", type=Path, default=HERE / "input" / "categories.txt")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--snapshots", type=Path, default=HERE / "snapshots")
    ap.add_argument("--site", type=Path, default=HERE / "site")
    args = ap.parse_args()

    t0, run_at = time.monotonic(), datetime.now(timezone.utc)
    starts = read_lines(args.input)
    prev_path = latest_snapshot(args.snapshots)
    previous = load_rows(prev_path) if prev_path else []
    known_sku = {r["url"]: r["sku"] for r in previous}  # products seen before need no product-page request
    client = PoliteClient(starts[0])
    pages = {"listing": 0, "product": 0}

    def parse_and_count(tree, url):
        pages["listing"] += 1
        return parse_listing(tree, url)

    def records():
        for start in starts:
            for rec in crawl(client, start, parse_and_count, next_sel="li.next a"):
                if rec["url"] in known_sku:
                    rec["sku"] = known_sku[rec["url"]]
                elif rec["url"]:
                    rec["sku"] = parse_upc(LexborHTMLParser(client.get_text(rec["url"])))
                    pages["product"] += 1
                yield rec

    report = write_outputs(records(), Row, args.out, key="sku")
    current = load_rows(args.out / "data.csv")
    rejected_urls = {json.loads(r["raw"]).get("url") for r in load_rows(args.out / "rejects.csv")}
    if report["stopped_early"]:
        changes, note = [], "skipped: the run stopped early, so unscraped products would look removed"
    elif not previous:
        changes, note = [], "no previous snapshot: this run is the baseline"
    else:
        changes, note = diff_rows(previous, current, keep_urls=rejected_urls), None
    write_diff(changes, args.out / "diff.csv")

    saved = None
    if not report["stopped_early"]:
        args.snapshots.mkdir(parents=True, exist_ok=True)
        saved = run_at.strftime("%Y-%m-%dT%H%M%SZ") + ".csv"
        shutil.copyfile(args.out / "data.csv", args.snapshots / saved)

    counts = {
        "added": sum(c["change"] == "added" for c in changes),
        "removed": sum(c["change"] == "removed" for c in changes),
        "changed": len({c["sku"] for c in changes if c["change"] == "changed"}),
    }
    report.update({
        "demo": "A: e-commerce price monitor",
        "target": "https://books.toscrape.com (public practice store)",
        "run_at": run_at.isoformat(timespec="seconds"),
        "duration_s": round(time.monotonic() - t0, 1),
        "categories": starts,
        "listing_pages_fetched": pages["listing"],
        "product_pages_fetched": pages["product"],
        "previous_snapshot": prev_path.name if prev_path else None,
        "saved_snapshot": saved,
        "diff": {**counts, "note": note},
    })
    write_report(report, args.out)
    build_site(args.out, args.site)

    against = f"snapshots/{prev_path.name}" if prev_path else "no snapshot"
    print(f"diff vs {against}: {counts['added']} added, {counts['removed']} removed, "
          f"{counts['changed']} changed" + (f" ({note})" if note else ""))
    print(f"rows: {report['rows']} | rejects: {report['rejects']} | duplicates skipped: {report['duplicates_skipped']}")
    print(f"columns: {', '.join(report['columns'])}")
    if report["stopped_early"]:
        print(f"stopped early: {report['stopped_early']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

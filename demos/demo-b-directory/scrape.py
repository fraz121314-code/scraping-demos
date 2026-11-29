"""Demo B: paginated directory scraper. One command: python scrape.py

Follows every next-page link from each URL in input/start_urls.txt, drops duplicate listings
(matched on the canonical URL), and writes out/data.csv (name,address,phone,rating,url),
out/rejects.csv and out/report.json. Then it rebuilds the demo page in site/.
"""
import argparse
import logging
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from build_site import build_site
from scraper.crawl import crawl
from scraper.fetch import PoliteClient
from scraper.models import Row
from scraper.output import load_rows, write_outputs, write_report
from scraper.parse import parse_listing

HERE = Path(__file__).resolve().parent


def read_lines(path: Path) -> list[str]:
    lines = (s.strip() for s in path.read_text(encoding="utf-8").splitlines())
    return [s for s in lines if s and not s.startswith("#")]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # crawl() already logs one line per page
    ap = argparse.ArgumentParser(description="Demo B: paginated directory scraper")
    ap.add_argument("--input", type=Path, default=HERE / "input" / "start_urls.txt")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--site", type=Path, default=HERE / "site")
    ap.add_argument("--include-archived", action="store_true", help="keep services no longer registered under the provider")
    args = ap.parse_args()

    t0, run_at = time.monotonic(), datetime.now(timezone.utc)
    starts = read_lines(args.input)
    client = PoliteClient(starts[0])
    pages, archived = {"n": 0}, []

    def parse_and_count(tree, url):
        pages["n"] += 1
        return parse_listing(tree, url)

    def records():
        for start in starts:
            for rec in crawl(client, start, parse_and_count, next_sel='a[rel="next"]'):
                if rec.pop("archived") and not args.include_archived:
                    archived.append(rec["name"])
                    continue
                yield rec

    report = write_outputs(records(), Row, args.out, key="url")
    rows = load_rows(args.out / "data.csv")
    report.update({
        "demo": "B: paginated directory scraper",
        "target": "cqc.org.uk provider 'services' pages listed in input/start_urls.txt",
        "run_at": run_at.isoformat(timespec="seconds"),
        "duration_s": round(time.monotonic() - t0, 1),
        "start_urls": starts,
        "pages_fetched": pages["n"],
        "archived_skipped": len(archived),
        "rating_counts": dict(Counter(r["rating"] for r in rows if r["rating"])),
    })
    write_report(report, args.out)
    build_site(args.out, args.site)

    print(f"pages followed: {pages['n']} | archived services left out: {len(archived)}")
    print(f"rows: {report['rows']} | rejects: {report['rejects']} | duplicates skipped: {report['duplicates_skipped']}")
    print(f"columns: {', '.join(report['columns'])}")
    if report["stopped_early"]:
        print(f"stopped early: {report['stopped_early']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

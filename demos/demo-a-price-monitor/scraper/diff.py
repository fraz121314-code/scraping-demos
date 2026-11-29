# scraper/diff.py: compare this run with the newest snapshot.
import csv
from decimal import Decimal
from pathlib import Path

TRACKED = ("title", "price", "currency", "in_stock", "url")
COLUMNS = ["change", "sku", "title", "field", "old", "new", "url"]


def load_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def latest_snapshot(folder: Path) -> Path | None:
    files = sorted(folder.glob("*.csv")) if folder.exists() else []
    return files[-1] if files else None


def _same(field: str, a: str, b: str) -> bool:
    return Decimal(a) == Decimal(b) if field == "price" else a == b  # "5" and "5.00" are the same price


def diff_rows(old: list[dict], new: list[dict], key: str = "sku", keep_urls: set | None = None) -> list[dict]:
    """added / removed / changed, one row per changed field. A product whose url is in keep_urls is
    never reported as removed: it was scraped this run but failed validation (see rejects.csv)."""
    keep_urls = keep_urls or set()
    before, after = {r[key]: r for r in old}, {r[key]: r for r in new}
    out = []
    for k in sorted(after.keys() - before.keys()):
        r = after[k]
        out.append({"change": "added", "sku": k, "title": r["title"], "field": "", "old": "",
                    "new": r["price"], "url": r["url"]})
    for k in sorted(before.keys() - after.keys()):
        r = before[k]
        if r["url"] not in keep_urls:
            out.append({"change": "removed", "sku": k, "title": r["title"], "field": "", "old": r["price"],
                        "new": "", "url": r["url"]})
    for k in sorted(before.keys() & after.keys()):
        for field in TRACKED:
            if not _same(field, before[k][field], after[k][field]):
                out.append({"change": "changed", "sku": k, "title": after[k]["title"], "field": field,
                            "old": before[k][field], "new": after[k][field], "url": after[k]["url"]})
    return out


def write_diff(changes: list[dict], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(changes)

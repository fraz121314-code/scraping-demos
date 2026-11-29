# scraper/output.py: validate, dedupe, write data.csv / rejects.csv / report.json.
import csv
import json
from pathlib import Path

from pydantic import BaseModel, ValidationError


def write_outputs(records, model: type[BaseModel], out: Path, key: str | None = None) -> dict:
    """Validate and dedupe records, write data.csv and rejects.csv, and return the report.
    A crawl that dies midway still leaves its partial data; the reason goes in report["stopped_early"]."""
    out.mkdir(parents=True, exist_ok=True)
    cols = list(model.model_fields)
    good, bad, seen, dupes, stopped = [], [], set(), 0, None
    try:
        for rec in records:
            try:
                row = model.model_validate(rec).model_dump(mode="json")
            except ValidationError as e:
                why = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
                bad.append({"error": why, "raw": json.dumps(rec, ensure_ascii=False, default=str)})
                continue
            if key:
                if row[key] in seen:
                    dupes += 1
                    continue
                seen.add(row[key])
            good.append({k: str(v).lower() if isinstance(v, bool) else v for k, v in row.items()})
    except Exception as e:  # blocked or crashed mid-crawl
        stopped = f"{type(e).__name__}: {e}"

    for name, fields, rows in (("data.csv", cols, good), ("rejects.csv", ["error", "raw"], bad)):
        with (out / name).open("w", newline="", encoding="utf-8-sig") as f:  # BOM: Excel reads UTF-8
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    return {
        "rows": len(good), "rejects": len(bad), "duplicates_skipped": dupes,
        "columns": cols, "stopped_early": stopped,
        "null_rate": {c: round(sum(r[c] in (None, "") for r in good) / len(good), 3) if good else None
                      for c in cols},
    }


def load_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_report(report: dict, out: Path) -> None:
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

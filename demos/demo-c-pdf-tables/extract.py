"""Demo C: PDF table extractor. One command: python extract.py

Finds the line-item table in every PDF in samples/ (any layout in extractor/layouts.py), validates
each line, and writes out/data.csv, out/rejects.csv and out/report.json: row count, null rate per
column, and a check that each invoice's lines add up to its printed subtotal. Then rebuilds site/.
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from build_site import build_site
from extractor.models import LineItem
from extractor.output import load_rows, write_outputs, write_report
from extractor.pdf_tables import extract_file

HERE = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser(description="Demo C: PDF table extractor")
    ap.add_argument("--input", type=Path, default=HERE / "samples", help="folder of PDFs")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--site", type=Path, default=HERE / "site")
    args = ap.parse_args()

    t0, run_at = time.monotonic(), datetime.now(timezone.utc)
    files = sorted(args.input.glob("*.pdf"))
    results = [extract_file(p) for p in files]
    report = write_outputs((rec for res in results for rec in res["records"]), LineItem, args.out)
    valid = Counter(r["source_file"] for r in load_rows(args.out / "data.csv"))
    rejected = Counter(json.loads(r["raw"]).get("source_file") for r in load_rows(args.out / "rejects.csv"))

    invoices = []
    for res in results:
        printed = res["subtotal_value"]
        check = ("no subtotal found" if printed is None
                 else "match" if abs(printed - res["line_sum"]) <= Decimal("0.01") else "mismatch")
        invoices.append({
            "file": res["file"], "layout": res["layout"], "invoice_no": res["invoice_no"], "pages": res["pages"],
            "lines_found": len(res["records"]), "rows_valid": valid[res["file"]], "rows_rejected": rejected[res["file"]],
            "printed_subtotal": res["printed_subtotal"],
            "sum_of_line_amounts": None if res["line_sum"] is None else str(res["line_sum"]),
            "subtotal_check": check, "problem": res["problem"],
        })
    report.update({
        "demo": "C: PDF table extractor",
        "input": [f.name for f in files],
        "run_at": run_at.isoformat(timespec="seconds"),
        "duration_s": round(time.monotonic() - t0, 1),
        "invoices": invoices,
    })
    write_report(report, args.out)
    build_site(args.out, args.site, args.input)

    for inv in invoices:
        print(f"{inv['file']}: invoice {inv['invoice_no']}, {inv['lines_found']} lines on {inv['pages']} page(s), "
              f"printed subtotal {inv['printed_subtotal']} vs lines {inv['sum_of_line_amounts']}: "
              f"{inv['subtotal_check']}" + (f", {inv['rows_rejected']} rejected" if inv["rows_rejected"] else ""))
    empty = {c: rate for c, rate in report["null_rate"].items() if rate}
    print("null rate: " + (", ".join(f"{c} {rate:.0%}" for c, rate in empty.items()) + ", every other column 0%"
                           if empty else "0% in every column"))
    print(f"rows: {report['rows']} | rejects: {report['rejects']} | duplicates skipped: {report['duplicates_skipped']}")
    print(f"columns: {', '.join(report['columns'])}")
    if report["stopped_early"]:
        print(f"stopped early: {report['stopped_early']}", file=sys.stderr)
    failed = [i["file"] for i in invoices if i["subtotal_check"] != "match"]
    if failed:
        print(f"subtotal check failed for: {', '.join(failed)}", file=sys.stderr)
    return 1 if report["stopped_early"] or failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""Builds the static demo page for demo C: site/index.html plus the run's files and the input PDFs
in site/data/. extract.py calls this after every run; `python build_site.py` rebuilds from out/."""
import csv
import html
import json
import shutil
from datetime import datetime
from pathlib import Path

CSS = """
:root{--paper:#F3F7F1;--rule:#CFE0D3;--row:#E8F0E8;--ink:#17324D;--text:#33393F;--muted:#5D676F;
--red:#B4232A;--ok:#2F6B3B;--display:"Bahnschrift","DIN Alternate","DIN Condensed","Barlow Condensed","Arial Narrow",sans-serif;
--body:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
*{box-sizing:border-box}
html{background:var(--paper);color:var(--text);font:16px/1.55 var(--body)}
body{margin:0}
body::before{content:"";position:fixed;top:0;bottom:0;left:28px;width:2px;background:var(--red);opacity:.5}
.page{max-width:1120px;margin:0 auto;padding:24px 28px 72px 68px}
.top{display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px 24px;color:var(--muted);font-size:.9rem;
border-bottom:1px solid var(--rule);padding-bottom:12px}
.top strong{color:var(--ink);font-weight:600}
h1{font-family:var(--display);font-weight:600;font-size:clamp(2.3rem,5.4vw,4.2rem);line-height:1.02;letter-spacing:-.01em;
color:var(--ink);margin:44px 0 18px;max-width:17ch}
.lede{max-width:64ch;font-size:1.08rem;margin:0}
h2{font-family:var(--display);font-weight:600;font-size:1.5rem;color:var(--ink);margin:52px 0 10px}
p{max-width:72ch}
.checks{list-style:none;margin:0;padding:0;max-width:78ch}
.checks li{display:grid;grid-template-columns:1.7rem 1fr;padding:9px 0;border-bottom:1px solid var(--rule)}
.mark{font-weight:700;color:var(--ok)}
.mark.flag{color:var(--red)}
.files{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px 32px}
a{color:var(--ink);text-underline-offset:3px}
a:hover{color:var(--red)}
a:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.table-wrap{overflow:auto;max-height:72vh;border-top:2px solid var(--ink);border-bottom:1px solid var(--rule);background:#FAFCF9}
table{border-collapse:collapse;width:100%;font-size:.92rem;font-variant-numeric:tabular-nums}
caption{text-align:left;color:var(--muted);font-size:.9rem;padding:0 0 8px}
th{position:sticky;top:0;background:var(--paper);color:var(--ink);text-align:left;font-weight:600;padding:8px 12px;
border-bottom:1px solid var(--ink);white-space:nowrap}
td{padding:6px 12px;border-bottom:1px solid var(--rule);vertical-align:top;white-space:nowrap}
td.wrap{white-space:normal;min-width:24ch}
tbody tr:nth-child(even) td{background:var(--row)}
td.num,th.num{text-align:right}
td.url{max-width:30ch;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
td.empty{color:var(--muted);font-style:italic}
.table-wrap.narrow{max-width:560px}
pre{background:#E6EEE7;border-left:3px solid var(--ink);padding:14px 16px;overflow-x:auto;font-size:.9rem;max-width:78ch}
code{font-family:ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (max-width:640px){body::before{left:12px}.page{padding:18px 16px 56px 30px}h1{margin-top:32px}}
"""


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def table(columns: list[str], rows: list[dict], caption: str, num=(), url=(), wrap=(), narrow=False) -> str:
    head = "".join(f'<th scope="col"{" class=num" if c in num else ""}>{esc(c)}</th>' for c in columns)
    body = []
    for r in rows:
        cells = []
        for c in columns:
            v = r.get(c, "")
            if v in (None, ""):
                cells.append('<td class="empty">empty</td>')
            elif c in url:
                cells.append(f'<td class="url"><a href="{esc(v)}" title="{esc(v)}">{esc(v)}</a></td>')
            else:
                cls = "num" if c in num else "wrap" if c in wrap else ""
                cells.append(f'<td{f" class={cls}" if cls else ""}>{esc(v)}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<div class="table-wrap{" narrow" if narrow else ""}" tabindex="0"><table><caption>{esc(caption)}</caption>'
            f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>")


def render(page: dict) -> str:
    checks = "".join(
        f'<li><span class="mark{"" if ok else " flag"}" aria-hidden="true">{"✓" if ok else "!"}</span><span>{text}</span></li>'
        for ok, text in page["checks"])
    files = "".join(f'<li><a href="{esc(href)}" download>{esc(label)}</a></li>' for href, label in page["files"])
    sections = "".join(f"<h2>{esc(title)}</h2>{body}" for title, body in page["sections"])
    run = esc("\n".join(page["run"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{esc(page["title"])}</title><style>{CSS}</style></head>
<body><div class="page">
<header class="top"><strong>{esc(page["name"])}</strong><span>{esc(page["when"])}</span></header>
<main>
<h1>{esc(page["headline"])}</h1>
<p class="lede">{page["lede"]}</p>
<h2>What was checked</h2><ul class="checks">{checks}</ul>
<h2>Files from this run</h2><ul class="files">{files}</ul>
{sections}
<h2>Run it yourself</h2><pre><code>{run}</code></pre>
</main></div></body></html>
"""


def build_site(out: Path, site: Path, pdf_dir: Path) -> Path:
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    rows, rejects = read_csv(out / "data.csv"), read_csv(out / "rejects.csv")
    (site / "data").mkdir(parents=True, exist_ok=True)
    for name in ("data.csv", "rejects.csv", "report.json"):
        shutil.copyfile(out / name, site / "data" / name)
    pdfs = sorted(pdf_dir.glob("*.pdf"))
    for pdf in pdfs:
        shutil.copyfile(pdf, site / "data" / pdf.name)

    cols, n, invoices = report["columns"], report["rows"], report["invoices"]
    when = datetime.fromisoformat(report["run_at"]).strftime("Run %d %b %Y, %H:%M UTC")
    checks = [(True, "Every row passed the schema: ISO date, numbers as numbers whatever the PDF's decimal mark, "
                     "ISO currency code, and amount equal to qty × unit price to the cent.")]
    for inv in invoices:
        pages = f"{inv['pages']} page{'s' if inv['pages'] != 1 else ''}"
        if inv["subtotal_check"] == "match":
            text = (f"{esc(inv['file'])}: invoice {esc(inv['invoice_no'])}, {inv['lines_found']} lines over {pages}. "
                    f"The lines add up to the printed subtotal, {esc(inv['printed_subtotal'])}.")
        else:
            text = (f"{esc(inv['file'])}: {esc(inv['subtotal_check'])}. Lines add up to "
                    f"{esc(inv['sum_of_line_amounts'])}, printed subtotal {esc(inv['printed_subtotal'])}.")
        checks.append((inv["subtotal_check"] == "match", text))
    checks.append((report["rejects"] == 0, f"{report['rejects']} lines rejected. Each one is listed below with its reason."))

    rejected = []
    for r in rejects:
        raw = json.loads(r["raw"])
        rejected.append({"file": raw.get("source_file"), "line": raw.get("line_no"), "description": raw.get("description"),
                         "qty": raw.get("qty"), "unit_price": raw.get("unit_price"), "amount": raw.get("amount"),
                         "reason": r["error"]})
    nulls = [{"column": c, "empty": sum(1 for r in rows if not r[c]), "rate": f"{rate:.0%}"}
             for c, rate in report["null_rate"].items()]
    files = [("data/data.csv", f"data.csv ({n} rows)"), ("data/rejects.csv", f"rejects.csv ({report['rejects']} rows)"),
             ("data/report.json", "report.json")] + [(f"data/{p.name}", f"{p.name} (input)") for p in pdfs]
    page = {
        "title": "Demo C: PDF table extractor",
        "name": "Demo C, PDF table extractor",
        "when": when,
        "headline": f"{n} invoice lines from {len(invoices)} PDFs, {len(cols)} columns, "
                    f"{report['rejects']} rejected",
        "lede": ("Finds the line-item table in each PDF, whatever the vendor's layout, and turns every line into a "
                 "checked CSV row. Each invoice's lines are added up and compared with the subtotal printed on it, "
                 "so a missed line can't slip through."),
        "checks": checks,
        "files": files,
        "sections": [
            ("Rejected lines", table(["file", "line", "description", "qty", "unit_price", "amount", "reason"], rejected,
                                     f"{len(rejected)} rows of rejects.csv", num={"line", "qty", "unit_price", "amount"},
                                     wrap={"description", "reason"})),
            ("Empty cells per column", table(["column", "empty", "rate"], nulls,
                                             f"Null rate across all {n} rows", num={"empty", "rate"}, narrow=True)
             + "<p>unit and section are empty where a layout has no such column; nothing is filled in.</p>"),
            ("The data", table(cols, rows, f"All {n} rows of data.csv",
                               num={"page", "line_no", "qty", "unit_price", "amount"},
                               wrap={"description", "vendor"})),
            ("How it works", "<p>Each vendor layout is one entry in <code>extractor/layouts.py</code>: its header "
                             "labels, decimal mark, date format and subtotal label. The extractor finds that header "
                             "on every page and places each value by the edge it is aligned to, so ruled tables, "
                             "whitespace-only tables and multi-page tables go through the same code. Wrapped "
                             "descriptions are joined and section rows such as HARDWARE fill the section column. "
                             "The three input PDFs are generated by <code>samples/make_samples.py</code> with "
                             "fictional vendors, because real invoices are private; one of them carries two "
                             "deliberate errors.</p>"),
        ],
        "run": ["pip install -r requirements.txt", "python extract.py"],
    }
    index = site / "index.html"
    index.write_text(render(page), encoding="utf-8")
    return index


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print(build_site(here / "out", here / "site", here / "samples"))

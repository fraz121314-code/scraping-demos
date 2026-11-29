"""Builds the static demo page: site/index.html plus copies of the run's files in site/data/.
scrape.py calls this after every run; `python build_site.py` rebuilds from out/ on its own."""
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


def build_site(out: Path, site: Path) -> Path:
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    rows, diff = read_csv(out / "data.csv"), read_csv(out / "diff.csv")
    (site / "data").mkdir(parents=True, exist_ok=True)
    for name in ("data.csv", "diff.csv", "rejects.csv", "report.json"):
        shutil.copyfile(out / name, site / "data" / name)

    cols, d = report["columns"], report["diff"]
    when = datetime.fromisoformat(report["run_at"]).strftime("Run %d %b %Y, %H:%M UTC")
    empty_cols = [c for c, rate in report["null_rate"].items() if rate]
    if d["note"]:
        diff_text = f"Change tracking: {esc(d['note'])}."
    else:
        diff_text = (f"Compared with the previous run ({esc(report['previous_snapshot'][:10])}): "
                     f"{d['added']} added, {d['removed']} removed, {d['changed']} changed. "
                     '<a href="data/diff.csv">diff.csv</a>')
    page = {
        "title": "Demo A: price monitor",
        "name": "Demo A, price monitor",
        "when": when,
        "headline": f"{report['rows']} products, {len(cols)} columns, {report['rejects']} rejected",
        "lede": ("Reads a store's category pages, follows every next-page link, and turns each product into a "
                 "checked CSV row. Each run is compared with the last one, so price and stock changes show up "
                 "in a diff file."),
        "checks": [
            (True, "Every row passed the schema: SKU, full title, price as a number, ISO currency code, "
                   "stock as true/false, absolute product URL."),
            (report["rejects"] == 0, f"{report['rejects']} rows rejected. Each reject is in "
                                     '<a href="data/rejects.csv">rejects.csv</a> with the reason.'),
            (True, f"{report['duplicates_skipped']} duplicate SKUs skipped."),
            (not empty_cols, "No empty cells in any column." if not empty_cols
             else f"Columns with empty cells: {esc(', '.join(empty_cols))}."),
            (True, diff_text),
        ],
        "files": [("data/data.csv", f"data.csv ({report['rows']} rows)"),
                  ("data/diff.csv", f"diff.csv ({len(diff)} changes)"),
                  ("data/rejects.csv", f"rejects.csv ({report['rejects']} rows)"),
                  ("data/report.json", "report.json")],
        "sections": [
            ("The data", table(cols, rows, f"All {report['rows']} rows of data.csv", num={"price"}, url={"url"}, wrap={"title"})),
            ("How it ran", f"<p>{report['listing_pages_fetched']} category pages and "
                           f"{report['product_pages_fetched']} product pages fetched, one request at a time with "
                           "a random 1 to 2 second gap, after checking robots.txt. Product pages are only fetched "
                           "for products the last run hadn't seen, to read their SKU. The target is "
                           "books.toscrape.com, a public practice store, so its prices don't change between runs; "
                           f"on a live store the same diff lists each change. Took {report['duration_s']} s.</p>"),
        ],
        "run": ["pip install -r requirements.txt", "python scrape.py"],
    }
    index = site / "index.html"
    index.write_text(render(page), encoding="utf-8")
    return index


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print(build_site(here / "out", here / "site"))

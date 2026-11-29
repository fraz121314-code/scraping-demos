"""Builds the static demo page for demo B: site/index.html plus copies of the run's files in site/data/.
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
    rows = read_csv(out / "data.csv")
    (site / "data").mkdir(parents=True, exist_ok=True)
    for name in ("data.csv", "rejects.csv", "report.json"):
        shutil.copyfile(out / name, site / "data" / name)

    cols, n = report["columns"], report["rows"]
    when = datetime.fromisoformat(report["run_at"]).strftime("Run %d %b %Y, %H:%M UTC")
    empties = {c: sum(1 for r in rows if not r[c]) for c in cols}
    empties = {c: k for c, k in empties.items() if k}
    ratings = ", ".join(f"{k} {v}" for k, v in sorted(report["rating_counts"].items(), key=lambda kv: -kv[1]))
    empty_text = ("No empty cells in any column." if not empties else
                  "Empty cells: " + ", ".join(f"{c} in {k} of {n} rows" for c, k in empties.items()) +
                  ". The source page lists no value for these, so nothing is guessed.")
    page = {
        "title": "Demo B: directory scraper",
        "name": "Demo B, directory scraper",
        "when": when,
        "headline": f"{n} care services, {len(cols)} columns, {report['rejects']} rejected",
        "lede": ("Reads a paginated directory, follows every next-page link, drops duplicate listings and turns "
                 "each entry into a checked CSV row with the phone number in one international format."),
        "checks": [
            (True, "Every row passed the schema: name and address present, phone in international format "
                   "(+44...), rating one of the regulator's four ratings, canonical page URL."),
            (report["rejects"] == 0, f"{report['rejects']} rows rejected. Each reject is in "
                                     '<a href="data/rejects.csv">rejects.csv</a> with the reason.'),
            (True, f"{report['duplicates_skipped']} duplicate listings skipped, matched on the canonical URL."),
            (True, f"Followed the next-page link through {report['pages_fetched']} pages until none was left."),
            (True, f"{report['archived_skipped']} archived services left out: the regulator marks a service archived "
                   "once it is no longer registered under that provider. Run with --include-archived to keep them."),
            (not empties, empty_text),
            (True, f"Ratings in the data: {ratings}."),
        ],
        "files": [("data/data.csv", f"data.csv ({n} rows)"),
                  ("data/rejects.csv", f"rejects.csv ({report['rejects']} rows)"),
                  ("data/report.json", "report.json")],
        "sections": [
            ("The data", table(cols, rows, f"All {n} rows of data.csv", url={"url"}, wrap={"name", "address"})),
            ("How it ran", f"<p>{report['pages_fetched']} listing pages fetched by following the next-page link, one "
                           "request at a time with a random 1 to 2 second gap, after checking robots.txt. The "
                           "listing already carries every field, so no detail pages were needed. "
                           f"Took {report['duration_s']} s.</p>"),
            ("Source and licence",
             "<p>Data from the providers' public pages on the Care Quality Commission website "
             '(<a href="https://www.cqc.org.uk">cqc.org.uk</a>). Contains public sector information licensed '
             'under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">'
             "Open Government Licence v3.0</a>.</p>"),
        ],
        "run": ["pip install -r requirements.txt", "python scrape.py"],
    }
    index = site / "index.html"
    index.write_text(render(page), encoding="utf-8")
    return index


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print(build_site(here / "out", here / "site"))

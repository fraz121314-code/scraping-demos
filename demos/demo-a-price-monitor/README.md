# Demo A: e-commerce price monitor

Crawls every page of the store categories in `input/categories.txt`, following next-page links.
Turns each product into a checked CSV row: `sku,title,price,currency,in_stock,url`.
Compares each run with the previous one and lists what changed in `out/diff.csv`.

## Run

```
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python scrape.py
```

A run ends by printing the diff summary, the row count and the column list. Tests: `python -m pytest -q` (offline, 9 tests).

## What's in the folder

- `input/categories.txt`: the sample input. 3 category URLs on books.toscrape.com, a public practice store: Travel, Mystery (2 pages) and Science Fiction, 59 books in all.
- `snapshots/`: one CSV per completed run; the newest is what the next run is compared with. The first real run (2026-11-28) is committed, so a fresh clone diffs against it.
- `scraper/`: `fetch.py` (polite client), `crawl.py` (pagination), `parse.py` (the site-specific selectors), `models.py` (the row contract), `output.py`, `diff.py`.
- `fixtures/` and `tests/`: 3 real pages saved from the site, and the tests that run against them.
- `site/`: the static demo page rebuilt after every run, with its Netlify and Vercel configs.
- `out/` (not committed): `data.csv`, `rejects.csv`, `diff.csv`, `report.json` from the latest run.

## Columns in data.csv

| Column | Meaning |
|---|---|
| `sku` | The UPC from the product page's "Product Information" table |
| `title` | Full title. The card's link text is cut short ("A Light in the ..."); its title attribute isn't. |
| `price` | A number with `.` as the decimal mark, no currency symbol |
| `currency` | ISO 4217 code mapped from the price symbol (£ → GBP) |
| `in_stock` | `true`/`false` from the availability text. Any other wording is rejected, not guessed. |
| `url` | Absolute product page URL |

## diff.csv

Columns `change,sku,title,field,old,new,url`. `added` puts the price in `new`, `removed` puts it in `old`, and `changed` gets one row per changed field (title, price, currency, in_stock, url). Prices are compared as numbers, so `5` and `5.00` are the same price.

A product that was scraped but rejected is not reported as removed. A run that stops early skips the diff and saves no snapshot, so nothing looks removed by mistake.

## How it treats the site

- robots.txt is checked first. books.toscrape.com has none (404), which means no rules.
- One request at a time, a random 1–2 s apart, with retries and backoff on 429 and 5xx ([scraping playbook](../../playbooks/scraping.md) §3).
- A product page is fetched only for products the newest snapshot doesn't have, to read the SKU. The first run fetched 4 category pages and 59 product pages in 96 s; later runs fetch the 4 category pages.
- The User-Agent names the demo but carries no contact address, because this repo is public. Add one for client work.

## Deploy the demo page

`site/` is a finished static page: neither platform installs or runs anything.

- Netlify: import the repo and set Base directory to `demos/demo-a-price-monitor/site`.
- Vercel: import the repo and set Root Directory to `demos/demo-a-price-monitor/site`.

To update the page, run `python scrape.py`, commit `site/` and `snapshots/`, and push.

## Known limits

- The practice store's prices never change, so real diffs come out empty. The diff logic is covered by tests with hand-made rows.
- Only "In stock" and "Out of stock" are recognised. The store only uses the first.
- A page that still fails after retries stops the whole run, by design: a partial run must not be diffed.

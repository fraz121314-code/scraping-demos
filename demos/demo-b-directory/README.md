# Demo B: paginated directory scraper

Follows every next-page link from each start URL in `input/start_urls.txt` until the listing ends.
Turns each listing into a checked CSV row, `name,address,phone,rating,url`, with phone numbers in one international format.
Drops duplicate listings by matching their canonical URL, and leaves out services marked archived.

## Run

```
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python scrape.py
```

A run ends by printing the pages followed, the row count and the column list. Tests: `python -m pytest -q` (offline, 12 tests).

## What's in the folder

- `input/start_urls.txt`: the sample input. Two care providers' public "services" pages on the Care Quality Commission (CQC) website. The run on 2026-11-28 followed 29 pages and kept 257 services.
- `scraper/`: `fetch.py` (polite client), `crawl.py` (follows `a[rel="next"]`), `parse.py` (the listing-card selectors), `canonical.py` (one URL form per page), `models.py` (the row contract, phone and rating rules), `output.py`.
- `fixtures/` and `tests/`: 4 real listing pages saved from the site: the first and last page of a 6-page listing, a page with archived services and a missing phone, and a page with an active service that has no rating yet.
- `site/`: the static demo page rebuilt after every run, with its Netlify and Vercel configs.
- `out/` (not committed): `data.csv`, `rejects.csv`, `report.json` from the latest run.

## Columns in data.csv

| Column | Meaning |
|---|---|
| `name` | Service name as listed |
| `address` | One line, as listed, with whitespace tidied |
| `phone` | E.164 (`+441234567890`), read as a UK number. Empty when the listing has none. A number that doesn't parse is a reject, not a guess. |
| `rating` | CQC overall rating: Outstanding, Good, Requires improvement or Inadequate. Empty when the service has no rating yet. Any other text is a reject. |
| `url` | Canonical URL of the service's CQC page: https, lower-case host, no tracking parameters, fragment or trailing slash. This is the dedupe key. |

## How it treats the site

- robots.txt is checked first. cqc.org.uk disallows `/search/` and admin paths; this demo only visits `/provider/` pages.
- One request at a time, a random 1–2 s apart, with retries and backoff on 429 and 5xx. The 29-page run took 43 s.
- Pagination follows `a[rel="next"]` until there is none. It stops at 500 pages or when a URL repeats, and a page with zero listings stops the run, because that means a block page or a changed layout.
- The regulator marks a service archived once it is no longer registered under that provider. Those are left out and counted (26 in the sample run); `--include-archived` keeps them.
- The listing already carries every field, so no detail pages are fetched.
- The User-Agent names the demo but carries no contact address, because this repo is public. Add one for client work.

## Source and licence

The data comes from cqc.org.uk. CQC publishes it under the Open Government Licence v3.0 and asks anyone using it to acknowledge CQC as the source; the demo page carries that acknowledgement. CQC also runs an API: for a client who needs this data on a schedule, check that first ([scraping playbook](../../playbooks/scraping.md) §2).

## Deploy the demo page

`site/` is a finished static page: neither platform installs or runs anything.

- Netlify: import the repo and set Base directory to `demos/demo-b-directory/site`.
- Vercel: import the repo and set Root Directory to `demos/demo-b-directory/site`.

To update the page, run `python scrape.py`, commit `site/`, and push.

## Known limits

- The sample run skipped 0 duplicates because each service appears once in these listings. Dedupe is tested by feeding the same real cards back in through a different URL form.
- The address stays on one line; it isn't split into street, town and postcode.
- Phone numbers are read as UK numbers. A directory in another country needs `PHONE_REGION` changed in `models.py`.
- Only the fields on the listing. Detail-page fields (registered manager, service types) would cost one request per service.

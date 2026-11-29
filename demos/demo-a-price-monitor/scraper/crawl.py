# scraper/crawl.py
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser

from scraper.fetch import PoliteClient, log


def crawl(client: PoliteClient, start: str, parse_page,
          next_sel: str = 'a[rel="next"]', max_pages: int = 500):
    """Follow next links from `start` and yield records. parse_page(tree, page_url) -> list[dict]."""
    url, seen = start, set()
    while url and url not in seen and len(seen) < max_pages:
        seen.add(url)
        tree = LexborHTMLParser(client.get_text(url))
        records = parse_page(tree, url)
        if not records:  # a 200 with nothing on it mid-crawl = block page or layout change
            raise RuntimeError(f"0 items on {url}: check for a block page or a changed layout")
        log.info("page %d: %d items %s", len(seen), len(records), url)
        yield from records
        nxt = tree.css_first(next_sel)
        href = nxt.attributes.get("href") if nxt else None
        url = urljoin(url, href) if href else None
    if url:  # ended with a next link still pending
        log.warning("stopped before %s (max_pages=%d reached or a next-link loop)", url, max_pages)

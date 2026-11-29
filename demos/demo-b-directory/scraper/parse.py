# scraper/parse.py: everything specific to the regulator's provider "services" pages.
from urllib.parse import urljoin

CARD = "header.service-header--provider-services"


def _text(node, sel: str) -> str | None:
    found = node.css_first(sel)
    return found.text(strip=True) if found else None


def parse_listing(tree, page_url: str) -> list[dict]:
    """One record per service card. `archived` marks closed services; scrape.py removes the key
    (and, by default, the record) before validation."""
    records = []
    for card in tree.css(CARD):
        link = card.css_first("h3.service-header__title a")
        href = link.attributes.get("href") if link else None
        records.append({
            "name": link.text(strip=True) if link else None,
            "address": _text(card, ".service-header__contact-info--address"),
            "phone": _text(card, ".service-header__contact-info--phone"),
            "rating": _text(card, ".overall-rating__value--value"),
            "url": urljoin(page_url, href) if href else None,
            "archived": card.css_first(".service-header--archived") is not None,
        })
    return records

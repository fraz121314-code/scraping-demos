# scraper/parse.py: everything specific to books.toscrape.com lives here.
from urllib.parse import urljoin

CURRENCY = {"£": "GBP"}


def _text(node, sel: str) -> str | None:
    found = node.css_first(sel)
    return found.text() if found else None


def parse_listing(tree, page_url: str) -> list[dict]:
    """One record per product card on a category page. The SKU is filled in later from the product page."""
    records = []
    for card in tree.css("article.product_pod"):
        link = card.css_first("h3 a")
        href = link.attributes.get("href") if link else None
        price = _text(card, "p.price_color") or ""
        records.append({
            "sku": None,
            # The link text is cut short ("A Light in the ..."); the title attribute holds the full title.
            "title": link.attributes.get("title") if link else None,
            "price": price,
            "currency": next((iso for sym, iso in CURRENCY.items() if sym in price), None),
            "in_stock": _text(card, "p.availability"),
            "url": urljoin(page_url, href) if href else None,
        })
    return records


def parse_upc(tree) -> str | None:
    """The UPC from the 'Product Information' table on a product page."""
    for row in tree.css("table.table tr"):
        th, td = row.css_first("th"), row.css_first("td")
        if th and td and th.text(strip=True) == "UPC":
            return td.text(strip=True)
    return None

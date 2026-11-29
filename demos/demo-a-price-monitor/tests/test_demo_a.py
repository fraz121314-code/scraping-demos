"""Offline tests on real pages saved from books.toscrape.com (fixtures/). Run: python -m pytest -q"""
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from selectolax.lexbor import LexborHTMLParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scraper.diff import diff_rows  # noqa: E402
from scraper.models import Row, parse_price  # noqa: E402
from scraper.parse import parse_listing, parse_upc  # noqa: E402

PAGE1 = "https://books.toscrape.com/catalogue/category/books/mystery_3/index.html"


def tree(name: str):
    return LexborHTMLParser((ROOT / "fixtures" / name).read_text(encoding="utf-8"))


def test_listing_page_has_20_cards_with_full_titles_and_absolute_urls():
    records = parse_listing(tree("mystery_page1.html"), PAGE1)
    assert len(records) == 20
    first = records[0]
    assert first["title"] == "Sharp Objects"
    assert first["url"] == "https://books.toscrape.com/catalogue/sharp-objects_997/index.html"
    assert first["currency"] == "GBP"
    assert all(r["title"] and not r["title"].endswith("...") for r in records)


def test_pagination_link_on_page_1_only():
    assert tree("mystery_page1.html").css_first("li.next a").attributes["href"] == "page-2.html"
    assert tree("mystery_page2.html").css_first("li.next a") is None
    assert len(parse_listing(tree("mystery_page2.html"), PAGE1)) == 12  # 32 books = 20 + 12


def test_upc_comes_from_the_product_page():
    assert parse_upc(tree("product_sharp_objects.html")) == "e00eb4fd7b871a48"


def test_parsed_record_validates_into_a_clean_row():
    rec = parse_listing(tree("mystery_page1.html"), PAGE1)[0] | {"sku": "e00eb4fd7b871a48"}
    row = Row.model_validate(rec)
    assert row.price == Decimal("47.82") and row.currency == "GBP" and row.in_stock is True


@pytest.mark.parametrize("raw", ["£9.99 – £14.99", "Call for price", ""])
def test_unparseable_prices_are_rejected_not_guessed(raw):
    with pytest.raises(ValueError):
        parse_price(raw)


def test_diff_reports_added_removed_and_changed_fields():
    # Hand-made rows (not scraped): the practice store never changes, so the diff logic is tested here.
    old = [{"sku": "a", "title": "A", "price": "10.00", "currency": "GBP", "in_stock": "true", "url": "u/a"},
           {"sku": "b", "title": "B", "price": "5", "currency": "GBP", "in_stock": "true", "url": "u/b"},
           {"sku": "c", "title": "C", "price": "7.50", "currency": "GBP", "in_stock": "true", "url": "u/c"}]
    new = [{"sku": "a", "title": "A", "price": "12.00", "currency": "GBP", "in_stock": "false", "url": "u/a"},
           {"sku": "b", "title": "B", "price": "5.00", "currency": "GBP", "in_stock": "true", "url": "u/b"},
           {"sku": "d", "title": "D", "price": "3.00", "currency": "GBP", "in_stock": "true", "url": "u/d"}]
    changes = diff_rows(old, new)
    kinds = sorted((c["change"], c["sku"], c["field"]) for c in changes)
    assert kinds == [("added", "d", ""), ("changed", "a", "in_stock"), ("changed", "a", "price"), ("removed", "c", "")]


def test_rejected_product_is_not_reported_as_removed():
    old = [{"sku": "c", "title": "C", "price": "7.50", "currency": "GBP", "in_stock": "true", "url": "u/c"}]
    assert diff_rows(old, [], keep_urls={"u/c"}) == []

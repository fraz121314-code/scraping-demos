"""Offline tests on real pages saved from the regulator's site (fixtures/). Run: python -m pytest -q"""
import sys
from pathlib import Path

import pytest
from selectolax.lexbor import LexborHTMLParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scraper.canonical import canonical_url  # noqa: E402
from scraper.models import Row, normalize_phone  # noqa: E402
from scraper.output import load_rows, write_outputs  # noqa: E402
from scraper.parse import parse_listing  # noqa: E402

BASE = "https://www.cqc.org.uk/provider/1-116865247/services"


def tree(name: str):
    return LexborHTMLParser((ROOT / "fixtures" / name).read_text(encoding="utf-8"))


def cards(name: str) -> list[dict]:
    return parse_listing(tree(name), BASE)


def clean(records: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "archived"} for r in records]


def test_first_page_has_10_cards_with_every_field():
    first = cards("services_page1.html")
    assert len(first) == 10
    assert first[0] == {
        "name": "Abbotsleigh Mews Care Home",
        "address": "Old Farm Road East, Sidcup, Kent, DA15 8AY",
        "phone": "(020) 8308 9590",
        "rating": "Good",
        "url": "https://www.cqc.org.uk/location/1-127515214",
        "archived": False,
    }


def test_next_link_is_followed_until_the_last_page():
    assert tree("services_page1.html").css_first('a[rel="next"]').attributes["href"] == (
        "/provider/1-116865247/services?page=2")
    assert tree("services_page6.html").css_first('a[rel="next"]') is None


def test_archived_cards_are_flagged_and_have_gaps():
    page3 = {c["name"]: c for c in cards("services_page3.html")}
    closed = page3["Crispins and Loadhams Nursing Home"]
    assert closed["archived"] is True and closed["rating"] is None and closed["phone"] == ""


def test_record_validates_and_phone_becomes_e164():
    row = Row.model_validate(clean(cards("services_page1.html"))[0])
    assert (row.phone, row.rating) == ("+442083089590", "Good")
    assert str(row.url) == "https://www.cqc.org.uk/location/1-127515214"


def test_missing_phone_and_rating_are_empty_not_invented():
    rec = clean(cards("services_page3.html"))[0] | {"phone": "", "rating": None}
    row = Row.model_validate(rec)
    assert row.phone is None and row.rating is None


@pytest.mark.parametrize("raw", ["01234 5", "call us", "0000 000 0000"])
def test_invalid_phone_numbers_are_rejected(raw):
    with pytest.raises(ValueError):
        normalize_phone(raw)


def test_unknown_rating_is_rejected_not_defaulted():
    rec = clean(cards("services_page1.html"))[0] | {"rating": "Excellent"}
    with pytest.raises(ValueError, match="unknown rating"):
        Row.model_validate(rec)


def test_canonical_url_removes_variants_of_the_same_page():
    same = ["HTTP://WWW.CQC.ORG.UK/location/1-127515214/", "https://www.cqc.org.uk/location/1-127515214?utm_source=x#top",
            "https://www.cqc.org.uk//location/1-127515214?referer=widget"]
    assert {canonical_url(u) for u in same} == {"https://www.cqc.org.uk/location/1-127515214"}
    assert canonical_url("https://x.test/a?b=2&a=1") == "https://x.test/a?a=1&b=2"


def test_listing_seen_twice_is_written_once(tmp_path):
    # The same real cards arrive twice, the second time through a different URL form.
    records = clean(cards("services_page1.html"))
    again = [r | {"url": r["url"] + "/?utm_source=newsletter"} for r in records]
    report = write_outputs(records + again, Row, tmp_path, key="url")
    assert (report["rows"], report["duplicates_skipped"], report["rejects"]) == (10, 10, 0)
    assert len(load_rows(tmp_path / "data.csv")) == 10


def test_active_service_without_a_rating_keeps_an_empty_rating():
    page = {c["name"]: c for c in parse_listing(tree("services_gainford_page2.html"),
                                                "https://www.cqc.org.uk/provider/1-101670641/services?page=2")}
    new_home = page["Lindisfarne Shotton"]
    assert new_home["archived"] is False and new_home["rating"] is None
    row = Row.model_validate({k: v for k, v in new_home.items() if k != "archived"})
    assert row.rating is None and row.phone == "+441915261132"

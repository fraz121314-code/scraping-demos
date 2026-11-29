"""Tests on the committed sample PDFs (samples/). Run: python -m pytest -q"""
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from extractor.models import LineItem, parse_amount  # noqa: E402
from extractor.output import load_rows, write_outputs  # noqa: E402
from extractor.pdf_tables import extract_file  # noqa: E402

SAMPLES = ROOT / "samples"


@pytest.fixture(scope="module")
def results():
    return {p.name: extract_file(p) for p in sorted(SAMPLES.glob("*.pdf"))}


@pytest.mark.parametrize("raw,sep,want", [
    ("£1,234.50", ".", "1234.50"), ("1.234,50 €", ",", "1234.50"), ("-£48.20", ".", "-48.20"),
    ("(48.20)", ".", "-48.20"), ("2,5", ",", "2.5"), ("$59.79", ".", "59.79"),
])
def test_amounts_parse_with_the_layouts_decimal_mark(raw, sep, want):
    assert parse_amount(raw, sep) == Decimal(want)


@pytest.mark.parametrize("raw", ["N/A", "—", "", None, "12,5"])
def test_unreadable_amounts_raise_instead_of_guessing(raw):
    with pytest.raises(ValueError):
        parse_amount(raw, ".")


def test_each_sample_is_recognised_and_adds_up_to_its_printed_subtotal(results):
    expected = {"invoice_uk_ruled.pdf": ("uk-ruled", "INV-2026-0417", 31, 2),
                "rechnung_de_plain.pdf": ("de-plain", "RE-88213", 12, 1),
                "invoice_us_sections.pdf": ("us-sections", "10293", 10, 1)}
    for name, (layout, number, lines, pages) in expected.items():
        res = results[name]
        assert (res["layout"], res["invoice_no"], len(res["records"]), res["pages"]) == (layout, number, lines, pages)
        assert res["subtotal_value"] == res["line_sum"]


def test_ruled_table_spans_two_pages_and_joins_wrapped_descriptions(results):
    recs = results["invoice_uk_ruled.pdf"]["records"]
    assert {r["page"] for r in recs} == {1, 2}
    wrapped = next(r for r in recs if r["sku"] == "SC-M6-25")
    assert wrapped["description"].endswith("that is no longer stocked")
    assert recs[-1]["sku"] == "DISC" and parse_amount(recs[-1]["amount"]) < 0


def test_german_layout_reads_decimal_commas_and_dates(results):
    rec = next(r for r in results["rechnung_de_plain.pdf"]["records"] if r["sku"] == "22-0912")
    row = LineItem.model_validate({k: v for k, v in rec.items() if k != "_ctx"}, context=rec["_ctx"])
    assert (row.qty, row.unit, row.amount, row.currency, row.invoice_date.isoformat()) == (
        Decimal("2.5"), "kg", Decimal("21.00"), "EUR", "2026-11-03")


def test_section_rows_label_the_lines_below_them(results):
    sections = [r["section"] for r in results["invoice_us_sections.pdf"]["records"]]
    assert sections[:5] == ["HARDWARE"] * 5 and sections[-1] == "SERVICES"


def test_planted_errors_become_rejects_with_reasons(results, tmp_path):
    recs = [dict(r) for r in results["invoice_us_sections.pdf"]["records"]]
    report = write_outputs(recs, LineItem, tmp_path)
    assert (report["rows"], report["rejects"]) == (8, 2)
    reasons = " / ".join(r["error"] for r in load_rows(tmp_path / "rejects.csv"))
    assert "amount 59.79 is not qty 3 x unit_price 19.99 = 59.97" in reasons
    assert "unit_price: Value error, need exactly one number in 'N/A'" in reasons
    raw = [json.loads(r["raw"]) for r in load_rows(tmp_path / "rejects.csv")]
    assert all("_ctx" not in r for r in raw)


def test_pdf_without_a_known_table_is_reported_not_guessed(tmp_path):
    from reportlab.pdfgen import canvas
    path = tmp_path / "letter.pdf"
    c = canvas.Canvas(str(path))
    c.drawString(72, 720, "Dear customer, thank you for your order.")
    c.save()
    res = extract_file(path)
    assert res["layout"] is None and res["records"] == [] and "no known table header" in res["problem"]

# extractor/pdf_tables.py: find the line-item table on every page and turn its rows into records.
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pdfplumber

from extractor.layouts import CURRENCY_SYMBOLS, LAYOUTS
from extractor.models import parse_amount

GAP = 4.5  # pt: a horizontal gap wider than this separates two cells
EDGE = 3.0  # pt: how far a value's aligned edge may sit from its column header's edge
LINE_TOL = 2.0  # pt: words whose tops differ by less than this sit on the same line


@dataclass
class Chunk:
    text: str
    x0: float
    x1: float


def page_lines(page) -> list[list[Chunk]]:
    """Words grouped into visual lines; each line split into chunks wherever the gap is wider than GAP."""
    rows: list[list[dict]] = []
    for w in sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"])):
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= LINE_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    lines = []
    for row in rows:
        chunks: list[Chunk] = []
        for w in sorted(row, key=lambda w: w["x0"]):
            if chunks and w["x0"] - chunks[-1].x1 <= GAP:
                chunks[-1] = Chunk(f"{chunks[-1].text} {w['text']}", chunks[-1].x0, w["x1"])
            else:
                chunks.append(Chunk(w["text"], w["x0"], w["x1"]))
        lines.append(chunks)
    return lines


def find_header(lines: list[list[Chunk]], layout: dict):
    """Index of the line holding every header label of the layout, and each column's header chunk."""
    for i, chunks in enumerate(lines):
        texts = [c.text.casefold() for c in chunks]
        if all(label.casefold() in texts for _, label, _ in layout["columns"]):
            return i, [(field, align, chunks[texts.index(label.casefold())]) for field, label, align in layout["columns"]]
    return None, None


def assign(chunks: list[Chunk], cols) -> tuple[dict, list[str]]:
    """Each chunk goes to the column whose header shares its aligned edge; anything else is stray."""
    cells, stray = {}, []
    for ch in chunks:
        for field, align, head in cols:
            if abs(ch.x0 - head.x0 if align == "left" else ch.x1 - head.x1) <= EDGE:
                cells[field] = f"{cells[field]} {ch.text}" if field in cells else ch.text
                break
        else:
            stray.append(ch.text)
    return cells, stray


def extract_file(path: Path) -> dict:
    """Every line item in one PDF as a raw record, plus the printed subtotal and the sum of the lines."""
    with pdfplumber.open(path) as pdf:
        pages = [page_lines(p) for p in pdf.pages]
    result = {"file": path.name, "pages": len(pages), "layout": None, "invoice_no": None, "records": [],
              "printed_subtotal": None, "subtotal_value": None, "line_sum": None, "problem": None}
    layout = next((lay for lay in LAYOUTS if pages and find_header(pages[0], lay)[0] is not None), None)
    if layout is None:
        result["problem"] = "no known table header on page 1"
        return result
    result["layout"] = layout["name"]
    first_page = "\n".join(" ".join(c.text for c in line) for line in pages[0])
    found_no, found_date = re.search(layout["invoice_no"], first_page), re.search(layout["date"], first_page)
    invoice_no = found_no.group(1) if found_no else None
    invoice_date = found_date.group(1) if found_date else None
    vendor = " ".join(c.text for c in pages[0][0])  # the letterhead's first line
    result["invoice_no"] = invoice_no

    items, section, subtotal = [], None, None
    for page_no, lines in enumerate(pages, start=1):
        start, cols = find_header(lines, layout)
        if start is None:
            continue
        for chunks in lines[start + 1:]:
            text = " ".join(c.text for c in chunks)
            if any(re.match(p, text) for p in layout["skip"]):
                continue
            cells, stray = assign(chunks, cols)
            if layout["subtotal"] in text:  # the totals block starts: read the subtotal, stop this page
                subtotal = cells.get("amount")
                break
            if any(cells.get(f) for f in ("qty", "unit_price", "amount")) or stray:
                items.append({"page": page_no, "section": section, "cells": cells, "stray": stray})
            elif set(cells) == {"description"} and items:  # a description that wrapped onto the next line
                items[-1]["cells"]["description"] += " " + cells["description"]
            elif set(cells) == {"sku"} and cells["sku"].isupper():  # a section row such as HARDWARE
                section = cells["sku"]
            elif cells:  # anything else inside the table is kept, so validation can reject it with a reason
                items.append({"page": page_no, "section": section, "cells": cells, "stray": stray})

    currency = next((iso for sym, iso in CURRENCY_SYMBOLS.items()
                     if any(sym in (it["cells"].get("amount") or "") for it in items)), None)
    ctx = {"decimal_sep": layout["decimal_sep"], "date_format": layout["date_format"]}
    line_sum = Decimal(0)
    for n, it in enumerate(items, start=1):
        c = it["cells"]
        rec = {"source_file": path.name, "page": it["page"], "invoice_no": invoice_no, "invoice_date": invoice_date,
               "vendor": vendor, "line_no": n, "section": it["section"], "sku": c.get("sku"),
               "description": c.get("description"), "qty": c.get("qty"), "unit": c.get("unit"),
               "unit_price": c.get("unit_price"), "amount": c.get("amount"), "currency": currency, "_ctx": ctx}
        if it["stray"]:  # text outside every column: not a field, so validation rejects the line and shows it
            rec["unplaced_text"] = " | ".join(it["stray"])
        result["records"].append(rec)
        try:
            line_sum += parse_amount(c.get("amount"), layout["decimal_sep"])
        except ValueError:
            pass  # an unreadable amount is a reject; it can't be counted toward the subtotal
    result["printed_subtotal"], result["line_sum"] = subtotal, line_sum
    if subtotal:
        result["subtotal_value"] = parse_amount(subtotal, layout["decimal_sep"])
    return result

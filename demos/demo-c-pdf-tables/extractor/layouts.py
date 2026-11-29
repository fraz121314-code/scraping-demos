# extractor/layouts.py: one entry per vendor layout. Supporting a new vendor format = adding an entry.
# columns: (field, header label exactly as printed, which edge the values are aligned to)
LAYOUTS = [
    {
        "name": "uk-ruled",
        "columns": [("sku", "Code", "left"), ("description", "Description", "left"), ("qty", "Qty", "right"),
                    ("unit_price", "Unit Price", "right"), ("amount", "Line Total", "right")],
        "decimal_sep": ".",
        "invoice_no": r"Invoice No:\s*(\S+)",
        "date": r"Invoice Date:\s*(\d{2}/\d{2}/\d{4})",
        "date_format": "%d/%m/%Y",  # day first: set per vendor, never guessed
        "subtotal": "Subtotal",
        "skip": [r"^Page \d+$"],
    },
    {
        "name": "de-plain",
        "columns": [("pos", "Pos.", "left"), ("sku", "Art.-Nr.", "left"), ("description", "Bezeichnung", "left"),
                    ("qty", "Menge", "right"), ("unit", "Einheit", "left"), ("unit_price", "Einzelpreis", "right"),
                    ("amount", "Gesamt", "right")],
        "decimal_sep": ",",
        "invoice_no": r"Rechnungsnummer:\s*(\S+)",
        "date": r"Datum:\s*(\d{2}\.\d{2}\.\d{4})",
        "date_format": "%d.%m.%Y",
        "subtotal": "Zwischensumme",
        "skip": [r"^Seite \d+$"],
    },
    {
        "name": "us-sections",
        "columns": [("sku", "Item", "left"), ("description", "Description", "left"), ("qty", "Qty", "right"),
                    ("unit", "Unit", "left"), ("unit_price", "Price", "right"), ("amount", "Amount", "right")],
        "decimal_sep": ".",
        "invoice_no": r"Invoice #\s*(\S+)",
        "date": r"Date:\s*([A-Z][a-z]{2} \d{1,2}, \d{4})",
        "date_format": "%b %d, %Y",
        "subtotal": "Subtotal",
        "skip": [r"^Page \d+$"],
    },
]

CURRENCY_SYMBOLS = {"£": "GBP", "€": "EUR", "$": "USD"}

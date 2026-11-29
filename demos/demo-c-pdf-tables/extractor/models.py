# extractor/models.py: the CSV contract for demo C. Field order = column order.
import re
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

_NUM = re.compile(r"\d(?:[\d.,'\s]*\d)?")


def parse_amount(raw: str | None, decimal_sep: str = ".") -> Decimal:
    """'£1,234.50' -> 1234.50 | ('1.234,50 €', ',') -> 1234.50 | '-£48.20' or '(48.20)' -> -48.20
    Raises on no number ('N/A', '—'), two numbers, or a value that doesn't fit decimal_sep."""
    if raw is None:
        raise ValueError("empty")
    nums = _NUM.findall(raw)
    if len(nums) != 1:
        raise ValueError(f"need exactly one number in {raw!r}")
    whole, _, frac = nums[0].partition(decimal_sep)
    groups, seps = re.split(r"\D", whole), set(re.findall(r"\D", whole))
    if len(seps) > 1 or (frac and not frac.isdigit()) or (len(groups) > 1 and len(groups[-1]) != 3):
        raise ValueError(f"{raw!r} doesn't fit decimal_sep={decimal_sep!r}")
    value = Decimal("".join(groups) + (f".{frac}" if frac else ""))
    before = raw[: raw.index(nums[0])]
    negative = "-" in before or "−" in before or (raw.strip().startswith("(") and raw.strip().endswith(")"))
    return -value if negative else value


class LineItem(BaseModel):
    """One invoice line per row."""
    model_config = ConfigDict(extra="forbid")  # an unexpected key is a reject, not a new column

    source_file: str
    page: int = Field(ge=1)
    invoice_no: str = Field(min_length=1)
    invoice_date: date
    vendor: str = Field(min_length=1)
    line_no: int = Field(ge=1)
    section: str | None
    sku: str | None
    description: str = Field(min_length=1)
    qty: Decimal = Field(gt=0)
    unit: str | None
    unit_price: Decimal
    amount: Decimal
    currency: str = Field(pattern=r"^[A-Z]{3}$")

    @field_validator("section", "sku", "description", "unit", mode="before")
    @classmethod
    def tidy_text(cls, v):
        if isinstance(v, str):
            return " ".join(v.split()) or None
        return v

    @field_validator("qty", "unit_price", "amount", mode="before")
    @classmethod
    def number_from_text(cls, v, info: ValidationInfo):
        if isinstance(v, str):
            return parse_amount(v, (info.context or {}).get("decimal_sep", "."))
        return v

    @field_validator("invoice_date", mode="before")
    @classmethod
    def date_from_text(cls, v, info: ValidationInfo):
        if isinstance(v, str):
            fmt = (info.context or {}).get("date_format")
            if not fmt:
                raise ValueError("no date format set for this layout")
            return datetime.strptime(v.strip(), fmt).date()
        return v

    @model_validator(mode="after")
    def amount_is_qty_times_price(self):
        expected = (self.qty * self.unit_price).quantize(Decimal("0.01"))
        if abs(expected - self.amount) > Decimal("0.01"):
            raise ValueError(f"amount {self.amount} is not qty {self.qty} x unit_price {self.unit_price} = {expected}")
        return self

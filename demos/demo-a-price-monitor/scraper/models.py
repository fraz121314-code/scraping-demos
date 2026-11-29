# scraper/models.py: the CSV contract for demo A. Field order = column order.
import re
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

DECIMAL_SEP = "."  # books.toscrape.com shows prices as "£51.77"
IN_STOCK = {"in stock"}
OUT_OF_STOCK = {"out of stock"}
_NUM = re.compile(r"\d(?:[\d.,'\s]*\d)?")


def parse_price(raw: str, decimal_sep: str = DECIMAL_SEP) -> Decimal:
    """'$1,299.00' -> 1299.00 | ('1.299,00 €', ',') -> 1299.00 | 'From £9.99' -> 9.99
    Refuses to guess: raises on no number, two numbers ('£9.99 – £14.99'),
    or a value that doesn't fit the locale ('12,5' with decimal_sep='.')."""
    nums = _NUM.findall(raw)
    if len(nums) != 1:
        raise ValueError(f"need exactly one number in {raw!r}")
    whole, _, frac = nums[0].partition(decimal_sep)
    groups, seps = re.split(r"\D", whole), set(re.findall(r"\D", whole))
    if len(seps) > 1 or (frac and not frac.isdigit()) or (len(groups) > 1 and len(groups[-1]) != 3):
        raise ValueError(f"{raw!r} doesn't fit decimal_sep={decimal_sep!r}")
    return Decimal("".join(groups) + (f".{frac}" if frac else ""))


class Row(BaseModel):
    """One product per row."""
    model_config = ConfigDict(extra="forbid")  # an unexpected key is a reject, not a new column

    sku: str = Field(min_length=1)  # the UPC printed on the product page
    title: str = Field(min_length=1)
    price: Decimal = Field(ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")  # ISO 4217
    in_stock: bool
    url: HttpUrl

    @field_validator("sku", "title", mode="before")
    @classmethod
    def squash_whitespace(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("price", mode="before")
    @classmethod
    def price_from_text(cls, v):
        return parse_price(v) if isinstance(v, str) else v

    @field_validator("in_stock", mode="before")
    @classmethod
    def stock_from_text(cls, v):
        if not isinstance(v, str):
            return v
        text = " ".join(v.lower().split())
        if text in IN_STOCK or text in OUT_OF_STOCK:
            return text in IN_STOCK
        raise ValueError(f"unknown stock text {v!r}: check the page, then add it to a set")

# scraper/models.py: the CSV contract for demo B. Field order = column order.
import phonenumbers
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from scraper.canonical import canonical_url

PHONE_REGION = "GB"  # numbers on this site are written the UK way, without +44
RATINGS = {"Outstanding", "Good", "Requires improvement", "Inadequate"}  # the regulator's four overall ratings


def normalize_phone(raw: str, region: str = PHONE_REGION) -> str:
    """'(020) 8308 9590' -> '+442083089590'. Raises on anything that isn't a valid number for the region."""
    try:
        number = phonenumbers.parse(raw, region)
    except phonenumbers.NumberParseException as e:
        raise ValueError(f"{raw!r} is not a phone number ({e})") from None
    if not phonenumbers.is_valid_number(number):
        raise ValueError(f"{raw!r} is not a valid {region} phone number")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


class Row(BaseModel):
    """One care home per row."""
    model_config = ConfigDict(extra="forbid")  # an unexpected key is a reject, not a new column

    name: str = Field(min_length=1)
    address: str = Field(min_length=1)
    phone: str | None  # E.164. Empty when the page lists no number.
    rating: str | None  # One of RATINGS. Empty when the service has no rating.
    url: HttpUrl  # canonical location page, also the dedupe key

    @field_validator("name", "address", mode="before")
    @classmethod
    def squash_whitespace(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("phone", mode="before")
    @classmethod
    def phone_to_e164(cls, v):
        if v is None or not str(v).strip():
            return None
        return normalize_phone(str(v))

    @field_validator("rating", mode="before")
    @classmethod
    def known_rating(cls, v):
        if v is None or not str(v).strip():
            return None
        text = " ".join(str(v).split())
        if text not in RATINGS:
            raise ValueError(f"unknown rating {v!r}: check the page, then add it to RATINGS")
        return text

    @field_validator("url", mode="before")
    @classmethod
    def canonical(cls, v):
        return canonical_url(v) if isinstance(v, str) else v

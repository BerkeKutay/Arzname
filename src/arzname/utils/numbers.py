"""Helpers for reading numbers written in Turkish format (e.g. 1.093,8)."""

import re
from decimal import Decimal

# Either dots as thousands separators (groups of exactly 3 digits), or plain digits.
# Both can have an optional comma decimal part. re.ASCII keeps \d to 0-9 only.
_TR_NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?", re.ASCII)


def parse_tr_number(text: str) -> Decimal:
    """Parse one Turkish-formatted number from a single table cell into a Decimal.

    Handles: "1.093,8", "(1.889.100.268)" (negative), "-1.234,5", "%1 64,19"
    (the PDF split the number with a space). The unit (%, milyon TL) is NOT
    handled here; it is stored in a separate field.

    Call it on one cell only, never on a whole line: all spaces are removed,
    so "12 34" would become 1234.

    Raises ValueError for anything that is not a valid Turkish number.
    """
    cleaned = "".join(text.replace("%", "").split())

    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative = True
        cleaned = cleaned[1:-1]
    elif cleaned.startswith(("-", "−")):  # hyphen-minus or Unicode minus sign
        negative = True
        cleaned = cleaned[1:]

    if not _TR_NUMBER.fullmatch(cleaned):
        raise ValueError(f"Not a valid Turkish number: {text!r}")

    value = Decimal(cleaned.replace(".", "").replace(",", "."))
    return -value if negative else value

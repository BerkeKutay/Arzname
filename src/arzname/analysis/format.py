"""Turkish number format for texts shown to readers."""

from decimal import Decimal


def tr(number: Decimal) -> str:
    """31360 -> "31.360", -21.9 -> "-21,9" (dot for thousands, comma for decimals)."""
    text = f"{number:,f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def tr_amount(number: Decimal) -> str:
    """Like `tr`, but a whole number such as 715915200.00 loses its useless ",00"."""
    return tr(number.to_integral_value()) if number == number.to_integral_value() else tr(number)

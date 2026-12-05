from decimal import Decimal

import pytest

from arzname.utils.numbers import parse_tr_number


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.093,8", Decimal("1093.8")),
        ("1.889.100.268", Decimal("1889100268")),
        ("164,19", Decimal("164.19")),
        ("0,5", Decimal("0.5")),
        ("1093", Decimal("1093")),
        ("(1.889.100.268)", Decimal("-1889100268")),
        ("-1.234,5", Decimal("-1234.5")),
        ("%1 64,19", Decimal("164.19")),
        ("  1.093,8 ", Decimal("1093.8")),
    ],
)
def test_parses_valid_turkish_numbers(text: str, expected: Decimal) -> None:
    assert parse_tr_number(text) == expected


@pytest.mark.parametrize("text", ["1.5", "1.09", "1,234.5", "abc", ""])
def test_rejects_invalid_input(text: str) -> None:
    with pytest.raises(ValueError):
        parse_tr_number(text)

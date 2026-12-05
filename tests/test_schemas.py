from decimal import Decimal

import pytest
from pydantic import ValidationError

from arzname.schemas import Deger, Kaynak


def make_kaynak(**changes: object) -> Kaynak:
    data: dict[str, object] = {
        "belge_id": "4028328c9e276fa9019e602ca66236c1",
        "sayfa": 6,
        "alinti": "Net Satışlar 125.438 31.360 31.767 101%",
    }
    data.update(changes)
    return Kaynak(**data)  # type: ignore[arg-type]


def make_deger(**changes: object) -> Deger:
    data: dict[str, object] = {
        "deger": Decimal("125438"),
        "olcek": "bin",
        "birim": "EUR",
        "kaynak": make_kaynak(),
    }
    data.update(changes)
    return Deger(**data)  # type: ignore[arg-type]


def test_deger_without_kaynak_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Deger(deger=Decimal("1"), birim="TL")  # type: ignore[call-arg]


@pytest.mark.parametrize("page", [0, -1])
def test_page_must_start_at_one(page: int) -> None:
    with pytest.raises(ValidationError):
        make_kaynak(sayfa=page)


@pytest.mark.parametrize("quote", ["", "x" * 201])
def test_quote_must_be_between_1_and_200_characters(quote: str) -> None:
    with pytest.raises(ValidationError):
        make_kaynak(alinti=quote)


def test_quote_of_exactly_200_characters_is_accepted() -> None:
    assert len(make_kaynak(alinti="x" * 200).alinti) == 200


def test_percent_with_a_scale_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_deger(birim="%", olcek="bin")


def test_kosul_defaults_to_none_and_scale_defaults_to_bir() -> None:
    value = Deger(deger=Decimal("5"), birim="adet", kaynak=make_kaynak())
    assert value.kosul is None
    assert value.olcek == "bir"


def test_kosul_is_kept() -> None:
    assert make_deger(kosul="TMS 29 etkisi hariç").kosul == "TMS 29 etkisi hariç"


def test_base_value_applies_the_scale() -> None:
    assert make_deger().base_value() == Decimal("125438000")


@pytest.mark.parametrize(
    ("scale", "expected"),
    [("bir", "1.5"), ("bin", "1500"), ("milyon", "1500000"), ("milyar", "1500000000")],
)
def test_base_value_for_each_scale(scale: str, expected: str) -> None:
    assert make_deger(deger=Decimal("1.5"), olcek=scale).base_value() == Decimal(expected)


def test_base_value_keeps_decimal_precision() -> None:
    value = make_deger(deger=Decimal("1093.8"), olcek="bin", birim="TL")
    assert value.base_value() == Decimal("1093800")
    assert isinstance(value.base_value(), Decimal)


def test_json_roundtrip_keeps_the_exact_value() -> None:
    value = make_deger(deger=Decimal("1093.8"), kosul="TMS 29 etkisi hariç")
    text = value.model_dump_json()
    assert '"1093.8"' in text  # Decimal is saved as text, never as a float
    assert Deger.model_validate_json(text) == value

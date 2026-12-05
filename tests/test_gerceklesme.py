from decimal import Decimal

import pytest
from pydantic import ValidationError

from arzname.schemas import Deger, Gerceklesme, Kaynak

KAYNAK = Kaynak(
    belge_id="4028328c9e276fa9019e602ca66236c1",
    sayfa=6,
    alinti="Net Satışlar 125.438 31.360 31.767 101%",
)


def eur(value: str, scale: str = "bin") -> Deger:
    return Deger(
        deger=Decimal(value),
        olcek=scale,  # type: ignore[arg-type]
        birim="EUR",
        kosul="TMS 29 etkisi hariç",
        kaynak=KAYNAK,
    )


def percent(value: str) -> Deger:
    return Deger(deger=Decimal(value), birim="%", kaynak=KAYNAK)


def make_row(**changes: object) -> Gerceklesme:
    data: dict[str, object] = {
        "kalem": "Net Satışlar",
        "donem": "01.01.2026-31.03.2026",
        "tahmin": eur("31360"),
        "gerceklesen": eur("31767"),
        "belge_orani": percent("101"),
    }
    data.update(changes)
    return Gerceklesme(**data)  # type: ignore[arg-type]


def test_valid_row_keeps_what_the_document_says() -> None:
    row = make_row()
    assert row.kalem == "Net Satışlar"
    assert row.tahmin.deger == Decimal("31360")
    assert row.gerceklesen.base_value() == Decimal("31767000")
    assert row.belge_orani is not None
    assert row.belge_orani.deger == Decimal("101")


def test_stated_ratio_is_optional() -> None:
    # Margin rows ("Brüt Kar Marjı (%)") have no stated ratio in the report.
    row = make_row(belge_orani=None)
    assert row.belge_orani is None


def test_stated_ratio_defaults_to_none() -> None:
    row = Gerceklesme(
        kalem="FAVÖK Marjı",
        donem="01.01.2026-31.03.2026",
        tahmin=percent("40.24"),
        gerceklesen=percent("22.7"),
    )
    assert row.belge_orani is None


@pytest.mark.parametrize("field", ["kalem", "donem"])
def test_label_and_period_must_not_be_empty(field: str) -> None:
    with pytest.raises(ValidationError):
        make_row(**{field: ""})


def test_forecast_and_actual_must_have_the_same_unit() -> None:
    other_unit = Deger(deger=Decimal("31767"), olcek="bin", birim="TL", kaynak=KAYNAK)
    with pytest.raises(ValidationError):
        make_row(gerceklesen=other_unit)


def test_forecast_and_actual_must_have_the_same_scale() -> None:
    with pytest.raises(ValidationError):
        make_row(gerceklesen=eur("31.767", scale="milyon"))


def test_stated_ratio_must_be_a_percentage() -> None:
    with pytest.raises(ValidationError):
        make_row(belge_orani=eur("101"))


def test_json_roundtrip() -> None:
    row = make_row()
    assert Gerceklesme.model_validate_json(row.model_dump_json()) == row

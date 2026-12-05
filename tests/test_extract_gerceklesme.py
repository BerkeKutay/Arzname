from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from arzname.extract.gerceklesme import build_rows, split_scale_and_unit
from arzname.schemas.cikti import SatirCikti, TabloCikti
from arzname.validate.checks import row_problems

PAGE_TEXT = (Path(__file__).parent / "fixtures" / "realization_table_page.txt").read_text(
    encoding="utf-8"
)
DOC = "4028328c9e276fa9019e602ca66236c1"

NET_SALES = SatirCikti(
    kalem="Net Satışlar",
    tahmin="31.360",
    gerceklesen="31.767",
    oran="101%",
    alinti="Net Satışlar 125.438 31.360 31.767 101%",
)
COST = SatirCikti(
    kalem="Satışların Maliyeti",
    tahmin="-17.564",
    gerceklesen="-24.742",
    oran="141%",
    alinti="Satışların Maliyeti -70.254 -17.564 -24.742 141%",
)
MARGIN = SatirCikti(
    kalem="Brüt Kar Marjı (%)",
    tahmin="44,0%",
    gerceklesen="22,1%",
    oran=None,
    alinti="Brüt Kar Marjı (%) 44,0% 44,0% 22,1%",
)


def make_table(*rows: SatirCikti) -> TabloCikti:
    return TabloCikti(
        olcek_birim_metni="Bin EUR",
        kosul="TMS 29 etkisi hariç",
        donem="01.01.2026-31.03.2026",
        satirlar=list(rows),
    )


# --- split_scale_and_unit ------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Bin EUR", ("bin", "EUR")),
        ("milyon TL", ("milyon", "TL")),
        ("BİN TL", ("bin", "TL")),
        ("Milyar USD", ("milyar", "USD")),
        ("TL", ("bir", "TL")),
        ("  bin   eur ", ("bin", "EUR")),
        ("Bin ABD Doları", ("bin", "USD")),
        ("BİN AMERİKAN DOLARI", ("bin", "USD")),
        ("Milyon ABD Doları", ("milyon", "USD")),
    ],
)
def test_splits_scale_and_unit(text: str, expected: tuple[str, str]) -> None:
    assert split_scale_and_unit(text) == expected


@pytest.mark.parametrize("text", ["", "Bin", "Bin Euro", "yüz TL", "Bin EUR TL"])
def test_unknown_scale_or_unit_raises(text: str) -> None:
    with pytest.raises(ValueError):
        split_scale_and_unit(text)


# --- the LLM-facing models -----------------------------------------------------------


def test_quote_of_a_row_is_limited_to_200_characters() -> None:
    with pytest.raises(ValidationError):
        SatirCikti(kalem="x", tahmin="1", gerceklesen="1", oran=None, alinti="x" * 201)


# --- build_rows ----------------------------------------------------------------------


def test_amounts_get_the_table_scale_unit_and_condition() -> None:
    [row] = build_rows(make_table(NET_SALES), belge_id=DOC, sayfa=6)
    assert row.kalem == "Net Satışlar"
    assert row.donem == "01.01.2026-31.03.2026"
    assert row.tahmin.deger == Decimal("31360")
    assert (row.tahmin.olcek, row.tahmin.birim) == ("bin", "EUR")
    assert row.tahmin.kosul == "TMS 29 etkisi hariç"
    assert row.gerceklesen.base_value() == Decimal("31767000")


def test_every_value_gets_its_source() -> None:
    [row] = build_rows(make_table(NET_SALES), belge_id=DOC, sayfa=6)
    for value in (row.tahmin, row.gerceklesen, row.belge_orani):
        assert value is not None
        assert value.kaynak.belge_id == DOC
        assert value.kaynak.sayfa == 6
        assert value.kaynak.alinti == NET_SALES.alinti


def test_negative_amounts_are_read() -> None:
    [row] = build_rows(make_table(COST), belge_id=DOC, sayfa=6)
    assert row.tahmin.deger == Decimal("-17564")
    assert row.gerceklesen.deger == Decimal("-24742")


def test_stated_ratio_becomes_a_percentage() -> None:
    [row] = build_rows(make_table(NET_SALES), belge_id=DOC, sayfa=6)
    assert row.belge_orani is not None
    assert row.belge_orani.deger == Decimal("101")
    assert row.belge_orani.birim == "%"
    assert row.belge_orani.olcek == "bir"


def test_margin_row_is_a_percentage_and_has_no_stated_ratio() -> None:
    [row] = build_rows(make_table(MARGIN), belge_id=DOC, sayfa=6)
    assert row.tahmin.deger == Decimal("44.0")
    assert row.tahmin.birim == "%"
    assert row.tahmin.olcek == "bir"
    assert row.belge_orani is None


@pytest.mark.parametrize("blank", ["", "  ", None])
def test_blank_stated_ratio_means_none(blank: str | None) -> None:
    row = NET_SALES.model_copy(update={"oran": blank})
    [result] = build_rows(make_table(row), belge_id=DOC, sayfa=6)
    assert result.belge_orani is None


def test_unreadable_number_raises() -> None:
    bad = NET_SALES.model_copy(update={"tahmin": "abc"})
    with pytest.raises(ValueError):
        build_rows(make_table(bad), belge_id=DOC, sayfa=6)


def test_rows_keep_their_order() -> None:
    rows = build_rows(make_table(NET_SALES, COST, MARGIN), belge_id=DOC, sayfa=6)
    assert [r.kalem for r in rows] == ["Net Satışlar", "Satışların Maliyeti", "Brüt Kar Marjı (%)"]


def test_rows_from_the_real_page_pass_every_validator_check() -> None:
    rows = build_rows(make_table(NET_SALES, COST, MARGIN), belge_id=DOC, sayfa=6)
    for row in rows:
        assert row_problems(row, {6: PAGE_TEXT}) == []


def test_a_row_without_a_forecast_cell_is_left_out_not_invented() -> None:
    # Some reports print margins for the actual period only; nothing to compare.
    no_forecast = SatirCikti(
        kalem="Brüt Kar Marjı",
        tahmin="",
        gerceklesen="5,5%",
        oran=None,
        alinti="Brüt Kar Marjı 5,5% 5,4% 7,7%",
    )
    rows = build_rows(make_table(NET_SALES, no_forecast), DOC, 6)
    assert [r.kalem for r in rows] == ["Net Satışlar"]


@pytest.mark.parametrize(
    ("text", "expected"), [("000 ABD Doları", ("bin", "USD")), ("000 TL", ("bin", "TL"))]
)
def test_000_is_a_thousands_marker(text: str, expected: tuple[str, str]) -> None:
    assert split_scale_and_unit(text) == expected


def test_yearly_forecast_cell_becomes_a_value_with_the_same_unit_and_source() -> None:
    row = NET_SALES.model_copy(update={"yillik_tahmin": "125.438"})
    [result] = build_rows(make_table(row), belge_id=DOC, sayfa=6)
    assert result.yillik_tahmin is not None
    assert result.yillik_tahmin.deger == Decimal("125438")
    assert (result.yillik_tahmin.olcek, result.yillik_tahmin.birim) == ("bin", "EUR")
    assert result.yillik_tahmin.kaynak.alinti == NET_SALES.alinti


def test_unit_line_in_brackets_is_read() -> None:
    assert split_scale_and_unit("(TL)") == ("bir", "TL")
    assert split_scale_and_unit("(Bin EUR)") == ("bin", "EUR")


def test_a_difference_in_points_is_not_a_stated_ratio() -> None:
    row = MARGIN.model_copy(update={"oran": "-2,8 puan"})
    [result] = build_rows(make_table(row), belge_id=DOC, sayfa=6)
    assert result.belge_orani is None

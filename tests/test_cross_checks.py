from decimal import Decimal

from arzname.schemas import Deger, FtrTahmini, Gerceklesme, Kaynak
from arzname.validate.cross_checks import ftr_vs_realization

FTR_DOC = "ftr"
REAL_DOC = "gercekleme"


def value(number: str, unit: str = "EUR", scale: str = "bin", quote: str = "q", doc: str = FTR_DOC):
    return Deger(
        deger=Decimal(number),
        olcek=scale,  # type: ignore[arg-type]
        birim=unit,  # type: ignore[arg-type]
        kaynak=Kaynak(belge_id=doc, sayfa=1, alinti=quote),
    )


def forecast(label: str, year: int, number: str, unit: str = "EUR", scale: str = "bin"):
    return FtrTahmini(kalem=label, yil=year, deger=value(number, unit, scale))


def realization(label: str, quote: str, period: str = "01.01.2026-31.03.2026") -> Gerceklesme:
    return Gerceklesme(
        kalem=label,
        donem=period,
        tahmin=value("31360", doc=REAL_DOC, quote=quote),
        gerceklesen=value("31767", doc=REAL_DOC, quote=quote),
    )


SALES_QUOTE = "Net Satışlar 125.438 31.360 31.767 101%"


def test_equal_annual_forecast_matches() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2026, "125438")], [realization("Net Satışlar", SALES_QUOTE)]
    )
    assert result.problems == []
    assert result.matched == ["Net Satışlar 2026"]


def test_different_annual_forecast_is_a_problem() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2026, "125000")], [realization("Net Satışlar", SALES_QUOTE)]
    )
    assert [p.code for p in result.problems] == ["cross_document_mismatch"]
    assert "125.438" in result.problems[0].message or "125438" in result.problems[0].message


def test_labels_are_compared_without_case_or_percent_sign() -> None:
    margin = "FAVÖK Marjı 40,24% 40,24% 22,7%"
    result = ftr_vs_realization(
        [forecast("FAVÖK Marjı (%)", 2026, "40.2", unit="%", scale="bir")],
        [realization("FAVÖK Marjı", margin)],
    )
    assert result.problems == []  # 40.24 against 40.2: the FTR prints one decimal
    assert result.matched == ["FAVÖK Marjı 2026"]


def test_items_only_one_document_has_are_skipped_not_reported() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2026, "125438")],
        [realization("Brüt Kar", "Brüt Kar 55.184 13.796 7.026 51%")],
    )
    assert result.problems == []
    assert result.matched == []


def test_year_of_the_realization_period_picks_the_ftr_year() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2027, "125438")], [realization("Net Satışlar", SALES_QUOTE)]
    )
    assert result.matched == []  # no 2026 forecast in the FTR, so nothing to compare


def test_a_different_unit_is_a_problem_not_a_silent_conversion() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2026, "125438", unit="TL")],
        [realization("Net Satışlar", SALES_QUOTE)],
    )
    assert [p.code for p in result.problems] == ["cross_document_unit"]


def test_a_quote_without_the_label_cannot_be_compared() -> None:
    result = ftr_vs_realization(
        [forecast("Net Satışlar", 2026, "125438")], [realization("Net Satışlar", "31.360 31.767")]
    )
    assert result.matched == []
    assert [p.code for p in result.problems] == ["annual_forecast_not_found"]


def test_negative_annual_value_in_the_quote_is_read() -> None:
    result = ftr_vs_realization(
        [forecast("Satışların Maliyeti", 2026, "-70254")],
        [realization("Satışların Maliyeti", "Satışların Maliyeti -70.254 -17.564 -24.742 141%")],
    )
    assert result.problems == []
    assert result.matched == ["Satışların Maliyeti 2026"]


def test_explicit_yearly_forecast_is_used_instead_of_the_quote() -> None:
    # Annual column LAST (Ekinciler layout): the first number after the label is the period
    # forecast, so reading the quote would be wrong. The explicit field fixes that.
    quote = "Net Satışlar 286.400 265.210 92,6% 572.801"
    row = realization("Net Satışlar", quote, "01.01.2026-30.06.2026").model_copy(
        update={"yillik_tahmin": value("572801", doc=REAL_DOC, quote=quote)}
    )
    result = ftr_vs_realization([forecast("Net Satışlar", 2026, "572801")], [row])
    assert result.problems == []
    assert result.matched == ["Net Satışlar 2026"]

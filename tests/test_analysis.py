from decimal import Decimal

from arzname.analysis.gerceklesme import compare, describe
from arzname.schemas import Deger, Gerceklesme, Kaynak
from arzname.validate.language import advice_language_problems


def val(number: str, unit: str = "EUR", scale: str = "bin") -> Deger:
    return Deger(
        deger=Decimal(number),
        olcek=scale,  # type: ignore[arg-type]
        birim=unit,  # type: ignore[arg-type]
        kaynak=Kaynak(belge_id="d", sayfa=1, alinti="q"),
    )


def row(label: str, forecast: str, actual: str, stated: str | None = None, unit: str = "EUR"):
    scale = "bir" if unit == "%" else "bin"
    return Gerceklesme(
        kalem=label,
        donem="01.01.2026-31.03.2026",
        tahmin=val(forecast, unit, scale),
        gerceklesen=val(actual, unit, scale),
        belge_orani=val(stated, "%", "bir") if stated else None,
    )


def test_ratio_is_actual_over_forecast_in_percent() -> None:
    result = compare(row("Net Satışlar", "31360", "31767", "101"))
    assert result.fark == Decimal(407)
    assert round(result.oran, 1) == Decimal("101.3")  # type: ignore[arg-type]
    assert result.belge_orani == Decimal(101)
    assert result.uyusmayan_oran is False


def test_negative_amounts_such_as_costs_give_a_positive_ratio() -> None:
    result = compare(row("Satışların Maliyeti", "-17564", "-24742", "141"))
    assert round(result.oran, 0) == Decimal(141)  # type: ignore[arg-type]
    assert result.fark == Decimal(-7178)


def test_percent_rows_have_a_difference_in_points_and_no_ratio() -> None:
    result = compare(row("Brüt Kar Marjı (%)", "44.0", "22.1", unit="%"))
    assert result.oran is None
    assert result.fark == Decimal("-21.9")


def test_zero_forecast_gives_no_ratio() -> None:
    assert compare(row("Vergi", "0", "5")).oran is None


def test_a_stated_ratio_far_from_ours_is_flagged() -> None:
    assert compare(row("Net Satışlar", "31360", "31767", "150")).uyusmayan_oran is True


def test_description_is_plain_turkish_and_has_the_numbers() -> None:
    text = describe(compare(row("Net Satışlar", "31360", "31767", "101")))
    assert text == (
        "Net Satışlar (01.01.2026-31.03.2026): tahmin 31.360, gerçekleşen 31.767 Bin EUR; "
        "fark 407; gerçekleşme oranı %101,3 (belgede %101)."
    )


def test_description_of_a_percent_row_uses_points() -> None:
    text = describe(compare(row("Brüt Kar Marjı (%)", "44.0", "22.1", unit="%")))
    assert "fark -21,9 puan" in text
    assert "oran" not in text.replace("gerçekleşme oranı", "")


def test_descriptions_pass_the_advice_language_scan() -> None:
    assert advice_language_problems(describe(compare(row("Net Satışlar", "1", "2")))) == []


def test_advice_words_are_found() -> None:
    codes = [p.code for p in advice_language_problems("Bu hisse ucuz, almanızı öneririz.")]
    assert codes == ["advice_language", "advice_language"]

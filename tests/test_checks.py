from decimal import Decimal
from pathlib import Path

from arzname.schemas import Deger, Gerceklesme, Kaynak
from arzname.validate.checks import (
    number_in_quote,
    quote_on_page,
    ratio_matches,
    row_problems,
)

PAGE_TEXT = (Path(__file__).parent / "fixtures" / "realization_table_page.txt").read_text(
    encoding="utf-8"
)
DOC = "4028328c9e276fa9019e602ca66236c1"


def kaynak(quote: str, page: int = 6) -> Kaynak:
    return Kaynak(belge_id=DOC, sayfa=page, alinti=quote)


def eur(value: str, quote: str) -> Deger:
    return Deger(deger=Decimal(value), olcek="bin", birim="EUR", kaynak=kaynak(quote))


def percent(value: str, quote: str) -> Deger:
    return Deger(deger=Decimal(value), birim="%", kaynak=kaynak(quote))


def make_row(forecast: str, actual: str, stated: str | None, quote: str) -> Gerceklesme:
    return Gerceklesme(
        kalem="Test",
        donem="01.01.2026-31.03.2026",
        tahmin=eur(forecast, quote),
        gerceklesen=eur(actual, quote),
        belge_orani=percent(stated, quote) if stated is not None else None,
    )


# --- quote_on_page -------------------------------------------------------------------


def test_quote_found_even_when_the_pdf_splits_it_over_lines() -> None:
    # In the real page the label and the numbers are on separate lines.
    assert quote_on_page(kaynak("Net Satışlar 125.438 31.360 31.767 101%"), PAGE_TEXT) == []


def test_quote_not_on_the_page_is_a_problem() -> None:
    problems = quote_on_page(kaynak("Net Satışlar 999.999"), PAGE_TEXT)
    assert [p.code for p in problems] == ["quote_not_on_page"]


# --- number_in_quote -----------------------------------------------------------------


def test_number_written_in_the_quote_is_accepted() -> None:
    assert number_in_quote(eur("31767", "Net Satışlar 125.438 31.360 31.767 101%")) == []


def test_negative_number_in_the_quote_is_accepted() -> None:
    assert number_in_quote(eur("-24742", "Satışların Maliyeti -70.254 -17.564 -24.742 141%")) == []


def test_percentage_in_the_quote_is_accepted() -> None:
    assert number_in_quote(percent("101", "Net Satışlar 125.438 31.360 31.767 101%")) == []


def test_number_missing_from_the_quote_is_a_problem() -> None:
    problems = number_in_quote(eur("31768", "Net Satışlar 125.438 31.360 31.767 101%"))
    assert [p.code for p in problems] == ["number_not_in_quote"]


# --- ratio_matches -------------------------------------------------------------------


def test_stated_ratio_matches_our_calculation() -> None:
    # 31767 / 31360 = 101.3 %, the report says 101 %
    assert ratio_matches(make_row("31360", "31767", "101", "q")) == []


def test_ratio_works_for_negative_amounts() -> None:
    # costs are negative in the report: -24742 / -17564 = 140.9 %
    assert ratio_matches(make_row("-17564", "-24742", "141", "q")) == []


def test_wrong_stated_ratio_is_a_problem() -> None:
    problems = ratio_matches(make_row("31360", "31767", "60", "q"))
    assert [p.code for p in problems] == ["ratio_mismatch"]


def test_ratio_difference_of_exactly_one_point_is_accepted() -> None:
    # 150 / 100 = 150 %; stated 151 is exactly 1 point away
    assert ratio_matches(make_row("100", "150", "151", "q")) == []
    assert [p.code for p in ratio_matches(make_row("100", "150", "152", "q"))] == ["ratio_mismatch"]


def test_row_without_stated_ratio_is_skipped() -> None:
    assert ratio_matches(make_row("40.24", "22.7", None, "q")) == []


def test_zero_forecast_is_reported_not_crashed() -> None:
    problems = ratio_matches(make_row("0", "5", "100", "q"))
    assert [p.code for p in problems] == ["ratio_not_computable"]


# --- row_problems --------------------------------------------------------------------


def test_correct_row_has_no_problems() -> None:
    quote = "Net Satışlar 125.438 31.360 31.767 101%"
    row = Gerceklesme(
        kalem="Net Satışlar",
        donem="01.01.2026-31.03.2026",
        tahmin=eur("31360", quote),
        gerceklesen=eur("31767", quote),
        belge_orani=percent("101", quote),
    )
    assert row_problems(row, {6: PAGE_TEXT}) == []


def test_row_collects_every_problem() -> None:
    quote = "Net Satışlar 111.111 22.222 33.333 44%"  # not in the document
    row = make_row("22222", "33333", "44", quote)
    codes = {p.code for p in row_problems(row, {6: PAGE_TEXT})}
    assert "quote_not_on_page" in codes
    assert "ratio_mismatch" in codes


def test_row_pointing_to_a_page_we_do_not_have_is_a_problem() -> None:
    row = make_row("31360", "31767", "101", "Net Satışlar 31.360 31.767 101%")
    codes = [p.code for p in row_problems(row, {1: "other page"})]
    assert "page_missing" in codes


def test_share_in_parentheses_is_found_in_the_quote() -> None:
    assert number_in_quote(percent("55", "Makine, ekipman (%55) 715.915.200,00")) == []


def test_second_number_of_a_range_is_not_read_as_negative() -> None:
    quote = "Finansal borçluluğun azaltılması %20-25"
    assert number_in_quote(percent("20", quote)) == []
    assert number_in_quote(percent("25", quote)) == []


def test_a_real_minus_sign_still_counts() -> None:
    quote = "Satışların Maliyeti -70.254 -17.564"
    assert number_in_quote(eur("70254", quote)) != []  # the sign matters
    assert number_in_quote(eur("-70254", quote)) == []


def test_a_line_break_after_a_hyphen_that_follows_a_digit_does_not_hide_the_quote() -> None:
    page = "Şirket net 1.301.664.000,00-\nTL kaynak elde etmiştir."
    kaynak = Kaynak(belge_id="d", sayfa=1, alinti="net 1.301.664.000,00-TL kaynak elde")
    assert quote_on_page(kaynak, page) == []


def test_other_changed_characters_are_still_found() -> None:
    page = "Şirket net 1.301.664.000,00-\nTL kaynak elde etmiştir."
    kaynak = Kaynak(belge_id="d", sayfa=1, alinti="net 1.301.664.001,00-TL")
    assert [p.code for p in quote_on_page(kaynak, page)] == ["quote_not_on_page"]

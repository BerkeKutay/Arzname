from pathlib import Path

from arzname.parse.finder import find_ftr_table_pages, score_ftr_table_page

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_the_forecast_table_page_scores_high() -> None:
    assert score_ftr_table_page(fixture("ftr_ocr_p41.txt")) >= 5


def test_a_chart_page_with_a_year_axis_scores_low() -> None:
    # Page 28 has a row of years too, but no cash flow table.
    assert score_ftr_table_page(fixture("ftr_ocr_p28.txt")) < 3


def test_a_text_page_scores_zero() -> None:
    assert score_ftr_table_page("Şirket'in satışları artmıştır.") == 0


def test_garbled_digits_do_not_stop_the_keywords() -> None:
    # Tesseract damages numbers, so we rely on the words and on the year row only.
    text = "Bin EUR\n2024 2025 2026 2027 2028 2029 2030 2031 2032 2033 Yıl\nFAVÖK s3677\n"
    assert score_ftr_table_page(text) >= 3


def test_year_row_needs_at_least_eight_years() -> None:
    few = "2024 2025 2026 2027\nFAVÖK"
    many = "2024 2025 2026 2027 2028 2029 2030 2031\nFAVÖK"
    assert score_ftr_table_page(many) > score_ftr_table_page(few)


def test_candidates_are_ranked_best_first_and_zero_scores_are_dropped() -> None:
    pages = {
        7: fixture("ftr_ocr_p07.txt"),
        28: fixture("ftr_ocr_p28.txt"),
        41: fixture("ftr_ocr_p41.txt"),
        42: "just text",
    }
    ranked = find_ftr_table_pages(pages)
    assert {r.page for r in ranked[:2]} == {7, 41}
    assert 42 not in [r.page for r in ranked]
    assert ranked[0].score >= ranked[-1].score


def test_equal_scores_prefer_the_later_page() -> None:
    # The detailed table is in the body of the report, the summary near the front.
    text = fixture("ftr_ocr_p41.txt")
    ranked = find_ftr_table_pages({5: text, 30: text})
    assert [r.page for r in ranked] == [30, 5]

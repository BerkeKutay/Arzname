import json
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel

from arzname.extract.ftr import build_forecasts, extract_ftr_page
from arzname.llm.client import ProviderResponse
from arzname.llm.log import read_calls
from arzname.llm.prompts import load_prompt, render
from arzname.schemas import Deger, FtrTahmini, Kaynak
from arzname.schemas.cikti import FtrSatirCikti, FtrTablosuCikti
from arzname.validate.ftr_checks import ftr_page_problems

ROOT = Path(__file__).parent.parent
GOLD = json.loads((ROOT / "eval" / "gold" / "ftr_hrket_p41.json").read_text(encoding="utf-8"))
DOC = GOLD["belge_id"]
PAGE = GOLD["sayfa"]


def gold_table() -> FtrTablosuCikti:
    return FtrTablosuCikti(
        birim_metni=GOLD["birim_metni"], yillar=GOLD["yillar"], satirlar=GOLD["satirlar"]
    )


def table(*rows: tuple[str, list[str]], years: list[str] | None = None) -> FtrTablosuCikti:
    years = years or ["2024", "2025", "2026"]
    return FtrTablosuCikti(
        birim_metni="Bin EUR",
        yillar=years,
        satirlar=[FtrSatirCikti(kalem=k, degerler=v, alinti=f"{k} {' '.join(v)}") for k, v in rows],
    )


def find(forecasts: list[FtrTahmini], kalem: str, yil: int) -> FtrTahmini:
    [match] = [f for f in forecasts if f.kalem == kalem and f.yil == yil]
    return match


# --- schema --------------------------------------------------------------------------


def test_forecast_year_must_be_realistic() -> None:
    value = Deger(deger=Decimal(1), birim="TL", kaynak=Kaynak(belge_id="x", sayfa=1, alinti="q"))
    with pytest.raises(ValueError):
        FtrTahmini(kalem="x", yil=24, deger=value)


# --- build_forecasts -----------------------------------------------------------------


def test_gold_table_gives_one_forecast_per_row_and_year() -> None:
    forecasts = build_forecasts(gold_table(), DOC, PAGE)
    assert len(forecasts) == 13 * 10


def test_amounts_have_scale_unit_and_source() -> None:
    forecasts = build_forecasts(gold_table(), DOC, PAGE)
    sales_2026 = find(forecasts, "Net Satışlar", 2026)
    assert sales_2026.deger.deger == Decimal("125438")
    assert (sales_2026.deger.olcek, sales_2026.deger.birim) == ("bin", "EUR")
    assert sales_2026.deger.base_value() == Decimal("125438000")
    assert sales_2026.deger.kaynak.sayfa == 41
    assert sales_2026.deger.kaynak.belge_id == DOC
    assert sales_2026.deger.kaynak.alinti.startswith("Net Satışlar 81.680")


def test_percent_cells_are_percentages() -> None:
    forecasts = build_forecasts(gold_table(), DOC, PAGE)
    growth = find(forecasts, "Yıllık büyüme (%)", 2025).deger
    assert (growth.deger, growth.birim, growth.olcek) == (Decimal("29.3"), "%", "bir")


def test_brackets_mean_negative() -> None:
    forecasts = build_forecasts(gold_table(), DOC, PAGE)
    assert find(forecasts, "Serbest Nakit Akımları (SNA)", 2024).deger.deger == Decimal("-17697")


def test_row_with_wrong_number_of_cells_raises() -> None:
    with pytest.raises(ValueError):
        build_forecasts(table(("Net Satışlar", ["1", "2"])), DOC, PAGE)


def test_empty_cells_are_skipped() -> None:
    forecasts = build_forecasts(table(("Vergi", ["5", "", "7"])), DOC, PAGE)
    assert [f.yil for f in forecasts] == [2024, 2026]


def test_garbled_year_with_digits_still_raises() -> None:
    # A header that looks like a year but is not readable must stop the run, not vanish.
    with pytest.raises(ValueError):
        build_forecasts(table(("Vergi", ["1"]), years=["2O26"]), DOC, PAGE)


# --- ftr_page_problems ---------------------------------------------------------------


def test_the_document_inconsistency_in_growth_2029_and_2030_is_found_and_nothing_else() -> None:
    problems = ftr_page_problems(build_forecasts(gold_table(), DOC, PAGE))
    assert [p.code for p in problems] == ["growth_mismatch", "growth_mismatch"]
    assert "2029" in problems[0].message
    assert "2030" in problems[1].message


def test_wrong_margin_is_reported() -> None:
    rows = [
        ("Net Satışlar", ["100", "200", "300"]),
        ("FAVÖK", ["40", "80", "120"]),
        ("FAVÖK Marjı (%)", ["%40,0", "%40,0", "%50,0"]),  # 120/300 is 40, not 50
    ]
    problems = ftr_page_problems(build_forecasts(table(*rows), DOC, PAGE))
    assert [p.code for p in problems] == ["margin_mismatch"]
    assert "2026" in problems[0].message


def test_checks_are_skipped_when_a_needed_row_is_missing() -> None:
    forecasts = build_forecasts(table(("FAVÖK Marjı (%)", ["%40", "%40", "%40"])), DOC, PAGE)
    assert ftr_page_problems(forecasts) == []


def test_years_must_follow_each_other() -> None:
    forecasts = build_forecasts(table(("Vergi", ["1", "2"]), years=["2024", "2026"]), DOC, PAGE)
    assert [p.code for p in ftr_page_problems(forecasts)] == ["years_not_consecutive"]


# --- extract_ftr_page ----------------------------------------------------------------


class FakeVisionProvider:
    name = "fake"

    def __init__(self, answer: BaseModel) -> None:
        self.answer = answer
        self.received_images: list[tuple[bytes, ...]] = []
        self.received_prompts: list[str] = []

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        self.received_images.append(tuple(images))
        self.received_prompts.append(prompt)
        parsed = schema.model_validate(self.answer.model_dump())
        return ProviderResponse(parsed=parsed, input_tokens=1000, output_tokens=500)


def test_page_image_is_sent_and_result_is_checked(tmp_path: Path) -> None:
    provider = FakeVisionProvider(gold_table())
    result = extract_ftr_page(
        provider=provider,
        model="m",
        image_png=b"\x89PNG-fake",
        belge_id=DOC,
        sayfa=PAGE,
        log_path=tmp_path / "log.jsonl",
        prices={},
        prompts_dir=ROOT / "prompts",
        now=lambda: datetime(2026, 12, 5, tzinfo=UTC),
    )
    assert provider.received_images == [(b"\x89PNG-fake",)]
    assert len(result.forecasts) == 130
    assert [p.code for p in result.problems] == ["growth_mismatch", "growth_mismatch"]
    [record] = read_calls(tmp_path / "log.jsonl")
    assert record.prompt_file == "ftr_tahmin.v1.md"
    assert record.document_id == DOC


def test_the_ftr_prompt_has_no_markers_and_renders() -> None:
    prompt = load_prompt("ftr_tahmin", 1, ROOT / "prompts")
    assert render(prompt.text, {}) == prompt.text


def test_year_labels_with_a_projection_suffix_are_read() -> None:
    # A1 Capital writes 2026P for projected years.
    forecasts = build_forecasts(table(("Vergi", ["5", "6"]), years=["2025", "2026P"]), DOC, PAGE)
    assert sorted(f.yil for f in forecasts) == [2025, 2026]


def test_unit_line_with_000_means_thousands() -> None:
    t = table(("Vergi", ["5"]), years=["2026"]).model_copy(
        update={"birim_metni": "(000 ABD Doları)"}
    )
    [forecast] = build_forecasts(t, DOC, PAGE)
    assert (forecast.deger.olcek, forecast.deger.birim) == ("bin", "USD")


def test_growth_check_uses_the_growth_row_under_sales_not_a_later_one() -> None:
    # Some reports repeat the label "Yıllık Büyüme" under expenses and under FAVÖK.
    t = table(
        ("Net Satışlar", ["100", "110", "121"]),
        ("Yıllık Büyüme", ["%0,0", "%10,0", "%10,0"]),
        ("FAVÖK", ["10", "20", "40"]),
        ("Yıllık Büyüme", ["%0,0", "%100,0", "%100,0"]),
    )
    assert ftr_page_problems(build_forecasts(t, DOC, PAGE)) == []


def test_rows_counted_in_days_get_the_day_unit_not_the_table_currency() -> None:
    t = table(("Ort. Ödeme Süresi (Gün)*", ["35", "40"]), years=["2025", "2026"])
    forecasts = build_forecasts(t, DOC, PAGE)
    assert {(f.deger.birim, f.deger.olcek) for f in forecasts} == {("gün", "bir")}


def test_partial_year_column_is_not_stored_as_a_full_year() -> None:
    # "2026/09*" is the remaining nine months of 2026, not the year: skip that column.
    t = table(("Net Satışlar", ["70", "100", "120"]), years=["2026/09T*", "2027", "2028"])
    forecasts = build_forecasts(t, DOC, PAGE)
    assert sorted(f.yil for f in forecasts) == [2027, 2028]


def test_year_header_with_footnote_marks_is_read() -> None:
    forecasts = build_forecasts(table(("Vergi", ["5", "6"]), years=["2027T", "2028*"]), DOC, PAGE)
    assert sorted(f.yil for f in forecasts) == [2027, 2028]


def test_rows_labelled_as_percent_or_margin_are_percentages_even_without_a_sign() -> None:
    t = table(
        ("FAVÖK Marjı (%)", ["27,5", "28,0"]),
        ("Brüt Kar Marjı", ["31,9", "32,8"]),
        ("Net Satışlar", ["100", "110"]),
        years=["2026", "2027"],
    )
    forecasts = build_forecasts(t, DOC, PAGE)
    assert find(forecasts, "FAVÖK Marjı (%)", 2026).deger.birim == "%"
    assert find(forecasts, "Brüt Kar Marjı", 2027).deger.birim == "%"
    assert find(forecasts, "Net Satışlar", 2026).deger.birim == "EUR"


@pytest.mark.parametrize("label", ["Baz Yıl", "Uç Değer", "Devam Eden Değer"])
def test_label_columns_without_digits_are_skipped(label: str) -> None:
    # Held-out ALBTN: the table ends with a "Baz Yıl" (base year) column, which is not a year.
    t = table(("Net Satışlar", ["100", "110", "999"]), years=["2026T", "2027T", label])
    forecasts = build_forecasts(t, DOC, PAGE)
    assert sorted(f.yil for f in forecasts) == [2026, 2027]


def test_date_headers_of_actual_year_ends_are_skipped() -> None:
    # Held-out CITAS: "31.12.2023 ... 2026 B": the dated columns are actuals, not forecasts.
    t = table(
        ("Satış Gelirleri", ["3.924", "8.622", "11.655", "16.399"]),
        years=["31.12.2023", "31.12.2025", "2026 B", "2027 B"],
    )
    assert sorted(f.yil for f in build_forecasts(t, DOC, PAGE)) == [2026, 2027]


def test_a_dated_header_with_a_projection_marker_is_still_a_forecast_year() -> None:
    t = table(("Net Satışlar", ["1", "2"]), years=["31.12.2026T", "31.12.2027 B"])
    assert sorted(f.yil for f in build_forecasts(t, DOC, PAGE)) == [2026, 2027]

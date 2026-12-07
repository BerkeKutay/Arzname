"""Read the forecast table of a price determination report (FTR) from a page image.

The FTR is a scan: the PDF has no text layer and OCR garbles the numbers in tables. So
a vision model reads the image and only copies what it sees (schemas/cikti.py). Python
then builds the values and checks them (validate/ftr_checks.py).
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from arzname.extract.gerceklesme import split_scale_and_unit
from arzname.llm.client import LlmProvider, complete_structured
from arzname.llm.log import ModelPrice
from arzname.llm.prompts import load_prompt
from arzname.schemas import Deger, FtrTahmini, Kaynak
from arzname.schemas.cikti import FtrTablosuCikti
from arzname.utils.numbers import parse_tr_number
from arzname.validate.checks import Problem
from arzname.validate.ftr_checks import ftr_page_problems

_DATE = re.compile(r"\d{1,2}\.\d{1,2}\.(\d{4})\s*(\D{0,3})")  # "31.12.2025", "31.12.2027T"
_YEAR = re.compile(r"(\d{4})\D{0,3}")  # P = projection; footnote marks are read as letters


def _year(text: str) -> int | None:
    """ "2026" and "2026P" (P = projection) give 2026. "2026/09*" is only part of a year
    (the remaining nine months): None, the column is skipped. A label with no digit at all
    ("Baz Yıl", "Uç Değer") is not a year column either: skipped. So is a year-end date such
    as "31.12.2025" (an actual), unless it carries a projection marker ("31.12.2027T").
    Anything else is an error."""
    cleaned = text.strip()
    if not any(char.isdigit() for char in cleaned):
        return None
    dated = _DATE.fullmatch(cleaned)
    if dated:  # a year-end date is an actual; only a projection marker makes it a forecast
        return int(dated.group(1)) if dated.group(2).strip() else None
    match = _YEAR.fullmatch(cleaned)
    if match:
        return int(match.group(1))
    if re.fullmatch(r"\d{4}\s*/\s*\d{1,2}\D{0,3}", cleaned):
        return None
    raise ValueError(f"Not a year column: {text!r}")


def _is_percent_row(label: str) -> bool:
    """Rows labelled "(%)" or "... Marjı" are percentages even when the cells print no sign."""
    text = label.replace("İ", "i").replace("I", "ı").lower()
    return "(%)" in text or "marj" in text


def _is_days_row(label: str) -> bool:
    """Rows such as "Ort. Ödeme Süresi (Gün)" count days, not money."""
    return "(gün" in label.replace("G", "g").replace("İ", "i").lower()


def build_forecasts(table: FtrTablosuCikti, belge_id: str, sayfa: int) -> list[FtrTahmini]:
    """One forecast for every row and year. Empty cells are skipped."""
    scale, unit = split_scale_and_unit(table.birim_metni.strip("() "))
    years = [_year(text) for text in table.yillar]  # None = partial year, skipped

    forecasts = []
    for row in table.satirlar:
        if len(row.degerler) != len(years):
            raise ValueError(
                f"Row {row.kalem!r} has {len(row.degerler)} cells for {len(years)} years"
            )
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=row.alinti)
        for year, cell in zip(years, row.degerler, strict=True):
            if year is None or not cell.strip():
                continue
            number = parse_tr_number(cell)
            if "%" in cell or _is_percent_row(row.kalem):
                value = Deger(deger=number, birim="%", kaynak=kaynak)
            elif _is_days_row(row.kalem):
                value = Deger(deger=number, birim="gün", kaynak=kaynak)
            else:
                value = Deger(deger=number, olcek=scale, birim=unit, kaynak=kaynak)
            forecasts.append(FtrTahmini(kalem=row.kalem, yil=year, deger=value))
    return forecasts


@dataclass(frozen=True)
class FtrExtraction:
    forecasts: list[FtrTahmini]
    problems: list[Problem]  # empty means every automatic check passed


def extract_ftr_page(
    *,
    provider: LlmProvider,
    model: str,
    image_png: bytes,
    belge_id: str,
    sayfa: int,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int = 1,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> FtrExtraction:
    """Send the page image to the vision model, build the forecasts, check them."""
    prompt = load_prompt("ftr_tahmin", prompt_version, prompts_dir)
    table = complete_structured(
        provider=provider,
        model=model,
        prompt=prompt,
        values={},  # the page is the image, there is nothing to fill into the text
        schema=FtrTablosuCikti,
        log_path=log_path,
        prices=prices,
        document_id=belge_id,
        images=[image_png],
        now=now,
    )
    forecasts = build_forecasts(table, belge_id, sayfa)
    return FtrExtraction(forecasts=forecasts, problems=ftr_page_problems(forecasts))

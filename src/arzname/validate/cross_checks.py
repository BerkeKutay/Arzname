"""Checks that compare two different documents of the same IPO.

The fiyat tespit raporu (FTR) forecasts a whole year. The assumption realization report
later repeats that annual forecast in its first column, next to the quarter columns. If both
documents are read correctly, the two numbers are equal. A difference means a misread
number or a real difference between the documents; either way a human should look.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from arzname.schemas import FtrTahmini, Gerceklesme
from arzname.utils.numbers import parse_tr_number
from arzname.validate.checks import Problem
from arzname.validate.ftr_checks import POINT_TOLERANCE, label_key

_NUMBER = re.compile(r"\(?-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?\)?(%?)")
_PERIOD_YEAR = re.compile(r"\.(\d{4})")


@dataclass
class CrossResult:
    matched: list[str] = field(default_factory=list)  # items that were compared and agree
    problems: list[Problem] = field(default_factory=list)


def _annual_forecast(row: Gerceklesme) -> tuple[Decimal, bool] | None:
    """The yearly forecast of a realization row: the explicit field, else read from the quote.

    Returns (number, is_percent), or None when the quote does not show it.
    """
    if row.yillik_tahmin is not None:
        return row.yillik_tahmin.deger, row.yillik_tahmin.birim == "%"
    # Older extractions have no explicit field: fall back to the first number after the label.
    quote = row.tahmin.kaynak.alinti
    start = quote.find(row.kalem)
    if start < 0:
        return None
    match = _NUMBER.search(quote, start + len(row.kalem))
    if match is None:
        return None
    number = parse_tr_number(match.group(0).rstrip("%"))
    return number, match.group(1) == "%"


def ftr_vs_realization(forecasts: list[FtrTahmini], rows: list[Gerceklesme]) -> CrossResult:
    by_item = {(label_key(f.kalem), f.yil): f for f in forecasts}
    result = CrossResult()
    seen: set[tuple[str, int]] = set()

    for row in rows:
        year_match = _PERIOD_YEAR.search(row.donem)
        if year_match is None:
            continue
        year = int(year_match.group(1))
        item = (label_key(row.kalem), year)
        forecast = by_item.get(item)
        name = f"{row.kalem} {year}"
        if forecast is None or item in seen:
            continue  # only one document has this item: nothing to compare
        seen.add(item)

        annual = _annual_forecast(row)
        if annual is None:
            result.problems.append(
                Problem(
                    "annual_forecast_not_found", f"{name}: alıntıda yıllık tahmin sütunu görünmüyor"
                )
            )
            continue
        number, is_percent = annual
        ftr_value = forecast.deger
        if is_percent != (ftr_value.birim == "%"):
            result.problems.append(
                Problem("cross_document_unit", f"{name}: biri yüzde, diğeri tutar")
            )
            continue
        # Realization rows carry the unit of their table; the annual column shares it.
        if not is_percent and (ftr_value.birim, ftr_value.olcek) != (
            row.tahmin.birim,
            row.tahmin.olcek,
        ):
            result.problems.append(
                Problem(
                    "cross_document_unit",
                    f"{name}: FTR'de birim {ftr_value.olcek} {ftr_value.birim}, "
                    f"gerçekleşme raporunda {row.tahmin.olcek} {row.tahmin.birim}",
                )
            )
            continue
        tolerance = POINT_TOLERANCE if is_percent else Decimal(0)
        if abs(number - ftr_value.deger) > tolerance:
            result.problems.append(
                Problem(
                    "cross_document_mismatch",
                    f"{name}: FTR'de {ftr_value.deger}, gerçekleşme raporunda {number}",
                )
            )
        else:
            result.matched.append(name)
    return result

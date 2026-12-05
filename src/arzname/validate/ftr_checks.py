"""Consistency checks for the FTR forecast table. Pure Python arithmetic with Decimal.

The page is an image, so the quote cannot be searched in text. We check instead that the
numbers agree with each other: a margin must equal profit / sales, and the yearly growth
must equal the change of the sales. A wrong reading (or an error in the document itself)
shows up as a mismatch.
"""

from decimal import Decimal

from arzname.schemas import FtrTahmini
from arzname.validate.checks import Problem

# The report prints percentages with one decimal, so we allow a difference of 0.1 point.
POINT_TOLERANCE = Decimal("0.1")

SALES = "netsatışlar"
GROWTH = "yıllıkbüyüme"
MARGIN_PAIRS = (("fvökmarjı", "fvök"), ("favökmarjı", "favök"))


def label_key(label: str) -> str:
    """Compare labels without case, spaces and "(%)"; Turkish İ and I need extra care."""
    text = label.replace("İ", "i").replace("I", "ı").lower()
    return text.replace("(%)", "").replace(" ", "")


def _series(forecasts: list[FtrTahmini], key: str) -> dict[int, Decimal]:
    return {f.yil: f.deger.deger for f in forecasts if label_key(f.kalem) == key}


def _growth_problems(forecasts: list[FtrTahmini]) -> list[Problem]:
    sales, stated = _series(forecasts, SALES), _series(forecasts, GROWTH)
    problems = []
    for year, printed in sorted(stated.items()):
        before, now = sales.get(year - 1), sales.get(year)
        if before is None or now is None or before == 0:
            continue  # the first year has no earlier year to compare with
        calculated = (now / before - 1) * 100
        if abs(calculated - printed) > POINT_TOLERANCE:
            problems.append(
                Problem(
                    "growth_mismatch",
                    f"{year}: the table says growth {printed}%, the sales give {calculated:.2f}%",
                )
            )
    return problems


def _margin_problems(forecasts: list[FtrTahmini]) -> list[Problem]:
    sales = _series(forecasts, SALES)
    problems = []
    for margin_key, profit_key in MARGIN_PAIRS:
        margins, profits = _series(forecasts, margin_key), _series(forecasts, profit_key)
        for year, printed in sorted(margins.items()):
            profit, revenue = profits.get(year), sales.get(year)
            if profit is None or revenue is None or revenue == 0:
                continue
            calculated = profit / revenue * 100
            if abs(calculated - printed) > POINT_TOLERANCE:
                problems.append(
                    Problem(
                        "margin_mismatch",
                        f"{year}: {margin_key} printed {printed}%, "
                        f"profit / sales gives {calculated:.2f}%",
                    )
                )
    return problems


def _year_problems(forecasts: list[FtrTahmini]) -> list[Problem]:
    years = sorted({f.yil for f in forecasts})
    if years and years != list(range(years[0], years[-1] + 1)):
        return [Problem("years_not_consecutive", f"The years are not consecutive: {years}")]
    return []


def ftr_page_problems(forecasts: list[FtrTahmini]) -> list[Problem]:
    """Run every check. A check whose rows are missing is skipped, not failed."""
    return _year_problems(forecasts) + _growth_problems(forecasts) + _margin_problems(forecasts)

"""Forecast vs actual: our own numbers, calculated in Python from the extracted values.

The report's printed ratio is kept only for comparison (CLAUDE.md section 6). Nothing here
judges the result: it states the forecast, the actual, the difference and the ratio.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from arzname.schemas import Gerceklesme
from arzname.validate.checks import RATIO_TOLERANCE

_ONE_PLACE = Decimal("0.1")


@dataclass(frozen=True)
class Karsilastirma:
    kalem: str
    donem: str
    birim_metni: str  # e.g. "Bin EUR", "%"
    tahmin: Decimal
    gerceklesen: Decimal
    fark: Decimal  # actual - forecast, in the unit of the table (points for % rows)
    oran: Decimal | None  # actual / forecast * 100; None for % rows or a zero forecast
    belge_orani: Decimal | None  # the ratio printed in the report
    uyusmayan_oran: bool  # printed ratio differs from ours by more than the rounding


def compare(row: Gerceklesme) -> Karsilastirma:
    forecast, actual = row.tahmin.deger, row.gerceklesen.deger
    is_percent = row.tahmin.birim == "%"
    ratio = None if is_percent or forecast == 0 else actual / forecast * 100
    stated = row.belge_orani.deger if row.belge_orani else None
    mismatch = ratio is not None and stated is not None and abs(ratio - stated) > RATIO_TOLERANCE
    scale = "" if row.tahmin.olcek == "bir" else row.tahmin.olcek.capitalize() + " "
    return Karsilastirma(
        kalem=row.kalem,
        donem=row.donem,
        birim_metni="%" if is_percent else f"{scale}{row.tahmin.birim}",
        tahmin=forecast,
        gerceklesen=actual,
        fark=actual - forecast,
        oran=ratio,
        belge_orani=stated,
        uyusmayan_oran=mismatch,
    )


def _tr(number: Decimal) -> str:
    """Turkish number format: 31360 -> "31.360", -21.9 -> "-21,9"."""
    text = f"{number:,f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def describe(item: Karsilastirma) -> str:
    """One factual Turkish sentence for the summary. No judgement words."""
    head = f"{item.kalem} ({item.donem}): "
    if item.birim_metni == "%":
        return (
            f"{head}tahmin %{_tr(item.tahmin)}, gerçekleşen %{_tr(item.gerceklesen)}; "
            f"fark {_tr(item.fark)} puan."
        )
    text = (
        f"{head}tahmin {_tr(item.tahmin)}, gerçekleşen {_tr(item.gerceklesen)} "
        f"{item.birim_metni}; fark {_tr(item.fark)}"
    )
    if item.oran is None:
        return text + "."
    ratio = item.oran.quantize(_ONE_PLACE, rounding=ROUND_HALF_UP)
    text += f"; gerçekleşme oranı %{_tr(ratio)}"
    if item.belge_orani is not None:
        text += f" (belgede %{_tr(item.belge_orani)}"
        text += ", hesabımızdan farklı)" if item.uyusmayan_oran else ")"
    return text + "."

"""Turn what the LLM read from a fund usage report into validated fund models.

Same idea as extract/gerceklesme.py: the LLM only copies text, and Python parses
numbers, reads ranges, splits units and adds the source.
"""

import re
from decimal import Decimal

from arzname.extract.gerceklesme import split_scale_and_unit
from arzname.schemas import Deger, FonGeliri, FonKullanimDurumu, FonKullanimPlani, Kaynak
from arzname.schemas.cikti import (
    DegerCikti,
    GelirCikti,
    KullanimSatiriCikti,
    KullanimSayfasiCikti,
    PlanSayfasiCikti,
)
from arzname.utils.numbers import parse_tr_number

_NUMBER = r"\d+(?:,\d+)?"
# "%50 - 60", "%20-25", "% 20 - %25", "%100", "%22,5": one number or a range of two.
_PERCENT_RANGE = re.compile(rf"%?\s*({_NUMBER})\s*(?:-\s*%?\s*({_NUMBER}))?", re.ASCII)


def parse_percent_range(text: str) -> tuple[Decimal, Decimal | None]:
    """Read "%50 - 60" as (50, 60) and "%100" as (100, None)."""
    cleaned = text.strip().strip("()").replace("–", "-").replace("—", "-")
    match = _PERCENT_RANGE.fullmatch(cleaned)
    if match is None:
        raise ValueError(f"Not a percentage or a range: {text!r}")
    low, high = match.groups()
    return parse_tr_number(low), parse_tr_number(high) if high is not None else None


def _percent(number: Decimal, kaynak: Kaynak) -> Deger:
    return Deger(deger=number, birim="%", kaynak=kaynak)


def _amount(cell: str, unit_text: str, kaynak: Kaynak) -> Deger:
    scale, unit = split_scale_and_unit(unit_text.strip("() "))
    return Deger(deger=parse_tr_number(cell), olcek=scale, birim=unit, kaynak=kaynak)


def build_plan_rows(page: PlanSayfasiCikti, belge_id: str, sayfa: int) -> list[FonKullanimPlani]:
    rows = []
    for item in page.plan_satirlari:
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
        low, high = parse_percent_range(item.oran)
        rows.append(
            FonKullanimPlani(
                amac=item.amac,
                oran_alt=_percent(low, kaynak),
                oran_ust=_percent(high, kaynak) if high is not None else None,
            )
        )
    return rows


def build_income(gelir: GelirCikti, belge_id: str, sayfa: int) -> FonGeliri:
    def make(item: DegerCikti) -> Deger:
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
        return _amount(item.metin, gelir.birim_metni, kaynak)

    return FonGeliri(
        brut=make(gelir.brut),
        tahmini_masraf=make(gelir.tahmini_masraf) if gelir.tahmini_masraf else None,
        gerceklesen_masraf=make(gelir.gerceklesen_masraf),
        net=make(gelir.net),
    )


def _usage_row(
    item: KullanimSatiriCikti, unit_text: str, belge_id: str, sayfa: int
) -> FonKullanimDurumu:
    kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
    share = None
    if item.pay is not None and item.pay.strip():
        low, high = parse_percent_range(item.pay)
        if high is not None:
            raise ValueError(f"A share must be one number, got a range: {item.pay!r}")
        share = _percent(low, kaynak)
    return FonKullanimDurumu(
        amac=item.amac,
        pay=share,
        toplam=_amount(item.toplam, unit_text, kaynak),
        kullanilan=_amount(item.kullanilan, unit_text, kaynak),
        kalan=_amount(item.kalan, unit_text, kaynak),
    )


def build_usage_rows(
    page: KullanimSayfasiCikti, belge_id: str, sayfa: int
) -> tuple[list[FonKullanimDurumu], FonKullanimDurumu | None]:
    """Return the purpose rows and, separately, the total row (None if the page has none)."""
    rows = [_usage_row(item, page.birim_metni, belge_id, sayfa) for item in page.satirlar]
    total = None
    if page.toplam_satiri is not None:
        total = _usage_row(page.toplam_satiri, page.birim_metni, belge_id, sayfa)
    return rows, total

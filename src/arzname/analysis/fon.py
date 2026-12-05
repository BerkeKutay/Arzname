"""Fund use: what the prospectus planned against what the fund usage report shows.

The plan is a share range ("%50-60"). Our share is calculated in Python as
allocated amount / net funds. The result says "inside" or "outside" the range, nothing else.
Purposes are paired by name; a purpose without a clear partner is reported, never guessed.
"""

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher

from arzname.analysis.format import tr, tr_amount
from arzname.schemas import FonGeliri, FonKullanimDurumu, FonKullanimPlani
from arzname.validate.checks import Problem

MATCH_THRESHOLD = 0.75  # name similarity (0 to 1) needed to call two purposes the same
_ONE_PLACE = Decimal("0.1")


@dataclass(frozen=True)
class FonKarsilastirma:
    amac: str  # the purpose as the usage report writes it
    plan_alt: Decimal
    plan_ust: Decimal
    pay: Decimal  # our share: allocated amount / net funds * 100
    aralikta: bool
    toplam: Decimal
    kullanilan: Decimal
    kalan: Decimal | None  # None when the report has no such column
    birim_metni: str  # e.g. "TL"


@dataclass
class FonSonucu:
    items: list[FonKarsilastirma] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)


def _name_key(name: str) -> str:
    lowered = name.replace("İ", "i").replace("I", "ı").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", lowered).split())


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _name_key(a), _name_key(b)).ratio()


def _pair(
    plans: list[FonKullanimPlani], rows: list[FonKullanimDurumu]
) -> list[tuple[FonKullanimPlani, FonKullanimDurumu]]:
    """One-to-one pairs, best similarity first, only above the threshold."""
    scored = sorted(
        (
            (_similarity(p.amac, r.amac), i, j)
            for i, p in enumerate(plans)
            for j, r in enumerate(rows)
        ),
        reverse=True,
    )
    used_plans: set[int] = set()
    used_rows: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for score, i, j in scored:
        if score < MATCH_THRESHOLD or i in used_plans or j in used_rows:
            continue
        used_plans.add(i)
        used_rows.add(j)
        pairs.append((i, j))
    return [(plans[i], rows[j]) for i, j in sorted(pairs, key=lambda x: x[1])]


def compare_fund(
    plans: list[FonKullanimPlani], rows: list[FonKullanimDurumu], income: FonGeliri
) -> FonSonucu:
    result = FonSonucu()
    net = income.net.base_value()
    pairs = _pair(plans, rows)
    paired_plans = {id(p) for p, _ in pairs}
    paired_rows = {id(r) for _, r in pairs}

    for plan, row in pairs:
        share = row.toplam.base_value() / net * 100
        low = plan.oran_alt.deger
        high = plan.oran_ust.deger if plan.oran_ust else low
        scale = "" if row.toplam.olcek == "bir" else row.toplam.olcek.capitalize() + " "
        result.items.append(
            FonKarsilastirma(
                amac=row.amac,
                plan_alt=low,
                plan_ust=high,
                pay=share,
                aralikta=low <= share <= high,
                toplam=row.toplam.deger,
                kullanilan=row.kullanilan.deger,
                kalan=row.kalan.deger if row.kalan else None,
                birim_metni=f"{scale}{row.toplam.birim}",
            )
        )
    for plan in plans:
        if id(plan) not in paired_plans:
            result.problems.append(
                Problem("plan_without_usage", f"{plan.amac!r} planına uyan kullanım satırı yok")
            )
    for row in rows:
        if id(row) not in paired_rows:
            result.problems.append(
                Problem("usage_without_plan", f"{row.amac!r} kullanım satırına uyan plan yok")
            )
    return result


def describe_fund(item: FonKarsilastirma) -> str:
    """One factual Turkish sentence. It says inside or outside the range, nothing more."""
    plan = (
        f"%{tr(item.plan_alt)}"
        if item.plan_alt == item.plan_ust
        else f"%{tr(item.plan_alt)}-{tr(item.plan_ust)}"
    )
    share = tr(item.pay.quantize(_ONE_PLACE, rounding=ROUND_HALF_UP))
    position = "içinde" if item.aralikta else "dışında"
    unit = item.birim_metni
    remaining = f", kalan {tr_amount(item.kalan)} {unit}" if item.kalan is not None else ""
    return (
        f"{item.amac}: planlanan pay {plan}, hesaplanan pay %{share} "
        f"({tr_amount(item.toplam)} {unit}); planlanan aralığın {position}; "
        f"kullanılan {tr_amount(item.kullanilan)} {unit}{remaining}."
    )

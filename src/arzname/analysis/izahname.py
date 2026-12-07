"""The prospectus (izahname) plan against the fund usage report.

Three facts, all calculated in Python and worded without any judgement:
1. the usage rows against the share ranges that the PROSPECTUS planned (inside / outside),
2. purposes whose range in the fund report differs from the prospectus,
3. the net income the prospectus expected against the net income the report states.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from arzname.analysis.fon import MATCH_THRESHOLD, FonSonucu, _pair, compare_fund
from arzname.analysis.format import tr, tr_amount
from arzname.schemas import FonGeliri, FonKullanimDurumu, FonKullanimPlani
from arzname.schemas.izahname import IzahnameOzeti
from arzname.validate.checks import Problem

__all__ = ["MATCH_THRESHOLD", "compare_prospectus_to_fund", "describe_change", "describe_net"]

_ONE_PLACE = Decimal("0.1")


@dataclass(frozen=True)
class PlanDegisimi:
    """A purpose whose planned range is not the same in the two documents."""

    amac: str  # as the prospectus writes it
    izahname_alt: Decimal
    izahname_ust: Decimal
    rapor_alt: Decimal
    rapor_ust: Decimal


@dataclass(frozen=True)
class NetKarsilastirma:
    beklenen: Decimal  # net income the prospectus expected (scale applied)
    gerceklesen: Decimal  # net funds the report states (scale applied)
    fark: Decimal  # gerceklesen - beklenen
    fark_yuzde: Decimal | None  # fark / beklenen * 100, None if the expected amount is 0
    birim: str  # e.g. "TL"


@dataclass
class IzahnameFonSonucu:
    kullanim: FonSonucu = field(default_factory=FonSonucu)
    degisimler: list[PlanDegisimi] = field(default_factory=list)
    net: NetKarsilastirma | None = None
    problems: list[Problem] = field(default_factory=list)


def _range(plan: FonKullanimPlani) -> tuple[Decimal, Decimal]:
    high = plan.oran_ust.deger if plan.oran_ust is not None else plan.oran_alt.deger
    return plan.oran_alt.deger, high


def compare_prospectus_to_fund(
    summary: IzahnameOzeti,
    fund_plans: list[FonKullanimPlani],
    usage: list[FonKullanimDurumu],
    income: FonGeliri,
) -> IzahnameFonSonucu:
    result = IzahnameFonSonucu()
    # 1. usage against the prospectus plan (the same calculation as for the report's own plan)
    result.kullanim = compare_fund(summary.plan, usage, income)

    # 2. plan ranges that differ between the prospectus and the fund report
    for plan, report_plan in _pair(summary.plan, fund_plans):
        low, high = _range(plan)
        r_low, r_high = _range(report_plan)
        if (low, high) != (r_low, r_high):
            result.degisimler.append(PlanDegisimi(plan.amac, low, high, r_low, r_high))

    # 3. expected against stated net income
    if summary.gelir is None:
        result.problems.append(
            Problem("expected_net_missing", "İzahnamede şirketin net geliri okunamadı")
        )
    elif (summary.gelir.net.birim, income.net.birim) != (income.net.birim,) * 2:
        result.problems.append(
            Problem(
                "net_unit_mismatch",
                f"İzahname net geliri {summary.gelir.net.birim}, "
                f"fon raporu {income.net.birim}: karşılaştırılmadı",
            )
        )
    else:
        expected = summary.gelir.net.base_value()
        actual = income.net.base_value()
        diff = actual - expected
        result.net = NetKarsilastirma(
            beklenen=expected,
            gerceklesen=actual,
            fark=diff,
            fark_yuzde=diff / expected * 100 if expected != 0 else None,
            birim=income.net.birim,
        )
    return result


def describe_net(net: NetKarsilastirma) -> str:
    direction = "fazla" if net.fark > 0 else "az"
    if net.fark == 0:
        return (
            f"İzahnamede beklenen net gelir {tr_amount(net.beklenen)} {net.birim}; "
            f"fon kullanım raporundaki net tutar aynı."
        )
    percent = (
        f" (%{tr(abs(net.fark_yuzde).quantize(_ONE_PLACE, rounding=ROUND_HALF_UP))})"
        if net.fark_yuzde is not None
        else ""
    )
    return (
        f"İzahnamede beklenen net gelir {tr_amount(net.beklenen)} {net.birim}; "
        f"fon kullanım raporunda net tutar {tr_amount(net.gerceklesen)} {net.birim}, "
        f"izahnamedekinden {tr_amount(abs(net.fark))} {net.birim}{percent} {direction}."
    )


def _share(low: Decimal, high: Decimal) -> str:
    return f"%{tr(low)}" if low == high else f"%{tr(low)}-{tr(high)}"


def describe_change(change: PlanDegisimi) -> str:
    return (
        f"{change.amac}: izahnamedeki plan {_share(change.izahname_alt, change.izahname_ust)}, "
        f"fon kullanım raporundaki plan {_share(change.rapor_alt, change.rapor_ust)}."
    )

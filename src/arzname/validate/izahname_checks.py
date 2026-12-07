"""Consistency checks for the offering summary. Arithmetic is done here, with Decimal."""

from arzname.schemas.izahname import IzahnameOzeti
from arzname.validate.checks import Problem, value_problems
from arzname.validate.fon_checks import plan_range_problems


def summary_problems(summary: IzahnameOzeti, pages: dict[int, str]) -> list[Problem]:
    """Source checks for every value, then: the shares add up, and gross - cost = net."""
    problems: list[Problem] = []
    y = summary.yapi
    for value in (
        y.sermaye_artirimi,
        y.ortak_satisi,
        y.toplam,
        y.halka_aciklik_oncesi,
        y.halka_aciklik_sonrasi,
        y.sirket_maliyeti,
    ):
        if value is not None:
            problems += value_problems(value, pages)

    sold = y.ortak_satisi.deger if y.ortak_satisi is not None else 0
    if y.sermaye_artirimi.deger + sold != y.toplam.deger:
        problems.append(
            Problem(
                "share_count_mismatch",
                f"Sermaye artırımı {y.sermaye_artirimi.deger} + ortak satışı {sold} "
                f"= {y.sermaye_artirimi.deger + sold}, belgede toplam {y.toplam.deger}",
            )
        )

    if summary.gelir is not None:
        for value in (summary.gelir.brut, summary.gelir.net):
            if value is not None:
                problems += value_problems(value, pages)
        brut, net, cost = summary.gelir.brut, summary.gelir.net, y.sirket_maliyeti
        if brut is not None and cost is not None:
            calculated = brut.base_value() - cost.base_value()
            if calculated != net.base_value():
                problems.append(
                    Problem(
                        "net_mismatch",
                        f"Brüt {brut.deger} - şirket maliyeti {cost.deger} = {calculated}, "
                        f"belgede net {net.deger}",
                    )
                )

    for plan in summary.plan:
        problems += value_problems(plan.oran_alt, pages)
        if plan.oran_ust is not None:
            problems += value_problems(plan.oran_ust, pages)
    problems += plan_range_problems(summary.plan)
    return problems

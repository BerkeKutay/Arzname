"""Consistency checks for a fund usage report. All arithmetic is done here, with Decimal.

Same rule as everywhere (CLAUDE.md section 2): the LLM only reads, Python calculates.
Every function returns a list of problems; an empty list means "nothing found".
"""

from decimal import Decimal

from arzname.schemas import FonGeliri, FonKullanimDurumu, FonKullanimPlani
from arzname.validate.checks import Problem, value_problems

# Reports round shares ("%22,5"), so a share may differ from amount / net by half a point.
SHARE_TOLERANCE = Decimal("0.5")


def income_problems(income: FonGeliri, pages: dict[int, str]) -> list[Problem]:
    """Source checks for every amount, then: gross - actual costs must equal the net funds."""
    problems: list[Problem] = []
    for value in (income.brut, income.tahmini_masraf, income.gerceklesen_masraf, income.net):
        if value is not None:
            problems += value_problems(value, pages)

    calculated = income.brut.base_value() - income.gerceklesen_masraf.base_value()
    if calculated != income.net.base_value():
        problems.append(
            Problem(
                "net_mismatch",
                f"Gross {income.brut.deger} - costs {income.gerceklesen_masraf.deger} "
                f"= {calculated}, but the report says net {income.net.deger}",
            )
        )
    return problems


def plan_range_problems(plans: list[FonKullanimPlani]) -> list[Problem]:
    """The planned shares must be able to add up to 100: lows <= 100 <= highs."""
    if not plans:
        return []
    low_sum = sum((p.oran_alt.deger for p in plans), Decimal(0))
    high_sum = sum(((p.oran_ust or p.oran_alt).deger for p in plans), Decimal(0))
    if low_sum <= 100 <= high_sum:
        return []
    return [
        Problem(
            "plan_range_impossible",
            f"Planned shares cannot add up to 100: lower ends {low_sum}, upper ends {high_sum}",
        )
    ]


def plan_page_problems(
    plans: list[FonKullanimPlani], income: FonGeliri | None, pages: dict[int, str]
) -> list[Problem]:
    problems: list[Problem] = []
    for plan in plans:
        problems += value_problems(plan.oran_alt, pages)
        if plan.oran_ust is not None:
            problems += value_problems(plan.oran_ust, pages)
    problems += plan_range_problems(plans)
    if income is not None:
        problems += income_problems(income, pages)
    return problems


def _row_problems(row: FonKullanimDurumu, net: FonGeliri | None) -> list[Problem]:
    problems: list[Problem] = []
    if row.kullanilan.base_value() + row.kalan.base_value() != row.toplam.base_value():
        problems.append(
            Problem(
                "used_plus_remaining_mismatch",
                f"{row.amac!r}: used {row.kullanilan.deger} + remaining {row.kalan.deger} "
                f"is not total {row.toplam.deger}",
            )
        )
    if row.pay is not None and net is not None and net.net.base_value() != 0:
        calculated = row.toplam.base_value() / net.net.base_value() * 100
        if abs(calculated - row.pay.deger) > SHARE_TOLERANCE:
            problems.append(
                Problem(
                    "share_mismatch",
                    f"{row.amac!r}: the label says {row.pay.deger}%, "
                    f"the amounts give {calculated:.1f}%",
                )
            )
    return problems


def usage_page_problems(
    rows: list[FonKullanimDurumu],
    total: FonKullanimDurumu | None,
    income: FonGeliri | None,
    pages: dict[int, str],
) -> list[Problem]:
    problems: list[Problem] = []
    all_rows = rows + ([total] if total is not None else [])
    for row in all_rows:
        for value in (row.pay, row.toplam, row.kullanilan, row.kalan):
            if value is not None:
                problems += value_problems(value, pages)
    for row in rows:
        problems += _row_problems(row, income)

    if total is not None:
        for name in ("toplam", "kullanilan", "kalan"):
            summed = sum((getattr(r, name).base_value() for r in rows), Decimal(0))
            if summed != getattr(total, name).base_value():
                problems.append(
                    Problem(
                        "rows_sum_mismatch",
                        f"Rows add up to {summed} for {name!r}, "
                        f"but the total row says {getattr(total, name).deger}",
                    )
                )
        if income is not None and total.toplam.base_value() != income.net.base_value():
            problems.append(
                Problem(
                    "usage_total_not_net",
                    f"Usage table total {total.toplam.deger} differs from "
                    f"net funds {income.net.deger}",
                )
            )
    return problems

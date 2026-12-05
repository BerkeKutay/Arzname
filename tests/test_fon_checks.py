from decimal import Decimal
from pathlib import Path

from arzname.extract.fon import build_income, build_plan_rows, build_usage_rows
from arzname.schemas import FonGeliri, FonKullanimDurumu, FonKullanimPlani
from arzname.schemas.cikti import (
    DegerCikti,
    GelirCikti,
    KullanimSatiriCikti,
    KullanimSayfasiCikti,
    PlanSatiriCikti,
    PlanSayfasiCikti,
)
from arzname.validate.fon_checks import (
    income_problems,
    plan_page_problems,
    usage_page_problems,
)

FIXTURES = Path(__file__).parent / "fixtures"
PAGE3 = (FIXTURES / "fon_page3.txt").read_text(encoding="utf-8")
PAGE4 = (FIXTURES / "fon_page4.txt").read_text(encoding="utf-8")
DOC = "4028328d9b5e6824019b74438c297664"


def codes(problems: list) -> set[str]:  # type: ignore[type-arg]
    return {p.code for p in problems}


# --- the real plan page (page 3) -----------------------------------------------------

PLAN = PlanSayfasiCikti(
    plan_satirlari=[
        PlanSatiriCikti(
            amac="Makine, ekipman, tesis ve proje yatırımları",
            oran="%50 - 60",
            alinti="Makine, ekipman, tesis ve proje yatırımları %50 - 60",
        ),
        PlanSatiriCikti(
            amac="Finansal borçluluğun azaltılması",
            oran="%20 - 25",
            alinti="Finansal borçluluğun azaltılması %20 - 25",
        ),
        PlanSatiriCikti(
            amac="Şirket’in işletme sermayesinin güçlendirilmesi",
            oran="%20 - 25",
            alinti="Şirket’in işletme sermayesinin güçlendirilmesi %20 - 25",
        ),
    ],
    gelir=GelirCikti(
        birim_metni="TL",
        brut=DegerCikti(
            metin="1.344.000.000",
            alinti="toplam 1.344.000.000-TL brüt nakit girişi sağlanmıştır.",
        ),
        tahmini_masraf=DegerCikti(
            metin="49.384.090",
            alinti="tahmin edilen 49.384.090-TL tutarındaki masraf ve maliyetler 42.336.000-TL",
        ),
        gerceklesen_masraf=DegerCikti(
            metin="42.336.000",
            alinti="tahmin edilen 49.384.090-TL tutarındaki masraf ve maliyetler 42.336.000-TL",
        ),
        net=DegerCikti(
            metin="1.301.664.000,00",
            alinti="Şirket net 1.301.664.000,00- TL kaynak elde etmiştir.",
        ),
    ),
)


def plans() -> list[FonKullanimPlani]:
    return build_plan_rows(PLAN, DOC, 3)


def income() -> FonGeliri:
    assert PLAN.gelir is not None
    return build_income(PLAN.gelir, DOC, 3)


def test_real_plan_page_has_no_problems() -> None:
    assert plan_page_problems(plans(), income(), {3: PAGE3}) == []


def test_plan_ranges_that_cannot_add_up_to_100_are_reported() -> None:
    # lower ends sum to 90 and upper ends to 110 in the real plan. Make it impossible:
    low = PLAN.plan_satirlari[0].model_copy(update={"oran": "%10 - 20"})
    page = PLAN.model_copy(update={"plan_satirlari": [low, *PLAN.plan_satirlari[1:]]})
    rows = build_plan_rows(page, DOC, 3)  # lower 50 -> 10, upper 60 -> 20: sum of uppers is 70
    assert "plan_range_impossible" in codes(plan_page_problems(rows, None, {3: PAGE3}))


def test_wrong_net_amount_is_reported() -> None:
    assert PLAN.gelir is not None
    wrong = PLAN.gelir.model_copy(
        update={"net": DegerCikti(metin="1.301.664.001,00", alinti="net 1.301.664.001,00-TL")}
    )
    problems = income_problems(build_income(wrong, DOC, 3), {3: PAGE3})
    assert "net_mismatch" in codes(problems)


def test_amount_not_on_the_page_is_reported() -> None:
    assert PLAN.gelir is not None
    wrong = PLAN.gelir.model_copy(
        update={"brut": DegerCikti(metin="1.344.000.000", alinti="toplam 9.999 brüt nakit")}
    )
    problems = income_problems(build_income(wrong, DOC, 3), {3: PAGE3})
    assert {"quote_not_on_page", "number_not_in_quote"} <= codes(problems)


# --- the real usage table (page 4) ---------------------------------------------------


def usage_row(amac: str, pay: str, amount: str, quote: str) -> KullanimSatiriCikti:
    return KullanimSatiriCikti(
        amac=amac, pay=pay, toplam=amount, kullanilan=amount, kalan="0", alinti=quote
    )


USAGE = KullanimSayfasiCikti(
    birim_metni="TL",
    satirlar=[
        usage_row(
            "Makine, ekipman, tesis ve proje yatırımları",
            "%55",
            "715.915.200,00",
            "Makine, ekipman, tesis ve proje yatırımları (%55) 715.915.200,00 715.915.200,00 0",
        ),
        usage_row(
            "Finansal borçluluğun azaltılması",
            "%22,5",
            "292.874.400,00",
            "Finansal borçluluğun azaltılması (%22,5) 292.874.400,00 292.874.400,00 0",
        ),
        usage_row(
            "İşletme sermayesinin güçlendirilmesi",
            "%22,5",
            "292.874.400,00",
            "İşletme sermayesinin güçlendirilmesi (%22,5) 292.874.400,00 292.874.400,00 0",
        ),
    ],
    toplam_satiri=usage_row(
        "Toplam",
        "",
        "1.301.664.000,00",
        "Toplam 1.301.664.000,00 1.301.664.000,00 0",
    ),
)


def usage() -> tuple[list[FonKullanimDurumu], FonKullanimDurumu | None]:
    return build_usage_rows(USAGE, DOC, 4)


def usage_with_first_row_changed(
    **changes: str,
) -> tuple[list[FonKullanimDurumu], FonKullanimDurumu | None]:
    first = USAGE.satirlar[0].model_copy(update=changes)
    page = USAGE.model_copy(update={"satirlar": [first, *USAGE.satirlar[1:]]})
    return build_usage_rows(page, DOC, 4)


def test_real_usage_table_has_no_problems() -> None:
    rows, total = usage()
    assert usage_page_problems(rows, total, income(), {4: PAGE4}) == []


def test_used_plus_remaining_must_equal_total() -> None:
    rows, total = usage_with_first_row_changed(kalan="5")
    problems = usage_page_problems(rows, total, None, {4: PAGE4})
    assert "used_plus_remaining_mismatch" in codes(problems)


def test_rows_must_add_up_to_the_total_row() -> None:
    rows, total = usage()
    assert total is not None
    assert "rows_sum_mismatch" in codes(usage_page_problems(rows[:2], total, None, {4: PAGE4}))


def test_share_must_match_amount_over_net() -> None:
    rows, total = usage_with_first_row_changed(pay="%40")
    problems = usage_page_problems(rows, total, income(), {4: PAGE4})
    assert "share_mismatch" in codes(problems)


def test_usage_total_must_equal_the_net_funds() -> None:
    real = income()
    other = real.model_copy(update={"net": real.net.model_copy(update={"deger": Decimal("1")})})
    rows, total = usage()
    problems = usage_page_problems(rows, total, other, {4: PAGE4})
    assert "usage_total_not_net" in codes(problems)

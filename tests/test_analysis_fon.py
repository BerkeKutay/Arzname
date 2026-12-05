from decimal import Decimal

from arzname.analysis.fon import compare_fund, describe_fund
from arzname.schemas import Deger, FonGeliri, FonKullanimDurumu, FonKullanimPlani, Kaynak
from arzname.validate.language import advice_language_problems

K = Kaynak(belge_id="d", sayfa=1, alinti="q")


def money(n: str) -> Deger:
    return Deger(deger=Decimal(n), birim="TL", kaynak=K)


def pct(n: str) -> Deger:
    return Deger(deger=Decimal(n), birim="%", kaynak=K)


def plan(name: str, low: str, high: str | None = None) -> FonKullanimPlani:
    return FonKullanimPlani(amac=name, oran_alt=pct(low), oran_ust=pct(high) if high else None)


def usage(name: str, total: str, used: str) -> FonKullanimDurumu:
    remaining = Decimal(total) - Decimal(used)
    return FonKullanimDurumu(
        amac=name, toplam=money(total), kullanilan=money(used), kalan=money(str(remaining))
    )


INCOME = FonGeliri(
    brut=money("1344000000"),
    gerceklesen_masraf=money("42336000"),
    net=money("1301664000"),
)

PLANS = [
    plan("Makine, ekipman, tesis ve proje yatırımları", "50", "60"),
    plan("Finansal borçluluğun azaltılması", "20", "25"),
    plan("Şirket’in işletme sermayesinin güçlendirilmesi", "20", "25"),
]
ROWS = [
    usage("Makine, ekipman, tesis ve proje yatırımları", "715915200", "715915200"),
    usage("Finansal borçluluğun azaltılması", "292874400", "292874400"),
    usage("İşletme sermayesinin güçlendirilmesi", "292874400", "292874400"),
]


def test_shares_are_calculated_from_the_amounts_and_the_net_funds() -> None:
    result = compare_fund(PLANS, ROWS, INCOME)
    assert result.problems == []
    shares = [round(i.pay, 1) for i in result.items if i.pay is not None]
    assert shares == [Decimal("55.0"), Decimal("22.5"), Decimal("22.5")]


def test_names_that_differ_a_little_are_matched() -> None:
    result = compare_fund(PLANS, ROWS, INCOME)
    assert [i.amac for i in result.items][2] == "İşletme sermayesinin güçlendirilmesi"
    assert result.items[2].plan_alt == Decimal(20)


def test_share_inside_the_plan_range_is_marked() -> None:
    assert all(i.aralikta for i in compare_fund(PLANS, ROWS, INCOME).items)


def test_share_outside_the_range_is_marked_without_judgement() -> None:
    rows = [usage("Makine, ekipman, tesis ve proje yatırımları", "1000000000", "1000000000")]
    item = compare_fund(PLANS[:1], rows, INCOME).items[0]
    assert item.aralikta is False
    assert item.pay is not None
    assert round(item.pay) == 77


def test_a_single_value_plan_is_a_range_of_one_point() -> None:
    item = compare_fund([plan("Tek amaç", "100")], [usage("Tek amaç", "1301664000", "0")], INCOME)
    assert item.items[0].plan_ust == Decimal(100)
    assert item.items[0].aralikta is True


def test_purposes_without_a_partner_are_reported_not_guessed() -> None:
    rows = [usage("Tamamen başka bir şey", "100", "100")]
    result = compare_fund(PLANS[:1], rows, INCOME)
    assert result.items == []
    assert sorted(p.code for p in result.problems) == ["plan_without_usage", "usage_without_plan"]


def test_description_is_factual_turkish() -> None:
    text = describe_fund(compare_fund(PLANS, ROWS, INCOME).items[0])
    assert text == (
        "Makine, ekipman, tesis ve proje yatırımları: planlanan pay %50-60, "
        "hesaplanan pay %55,0 (715.915.200 TL); planlanan aralığın içinde; "
        "kullanılan 715.915.200 TL, kalan 0 TL."
    )
    assert advice_language_problems(text) == []


# --- planned amounts given as a min-max range (İsvea layout) -------------------------


def range_usage(name: str, low: str, high: str, used: str) -> FonKullanimDurumu:
    return FonKullanimDurumu(
        amac=name, toplam_alt=money(low), toplam_ust=money(high), kullanilan=money(used)
    )


NET = FonGeliri(net=money("1214499000"))


def test_range_row_needs_a_single_amount_or_a_full_range() -> None:
    import pytest

    with pytest.raises(ValueError):
        FonKullanimDurumu(amac="x", kullanilan=money("0"))
    with pytest.raises(ValueError):
        FonKullanimDurumu(amac="x", toplam_alt=money("1"), kullanilan=money("0"))
    with pytest.raises(ValueError):
        FonKullanimDurumu(
            amac="x", toplam=money("5"), toplam_alt=money("1"), toplam_ust=money("9"),
            kullanilan=money("0"),
        )  # fmt: skip


def test_range_row_is_consistent_with_the_plan_and_has_no_verdict() -> None:
    plans = [plan("Büyümenin Finansmanı", "15", "25")]
    rows = [range_usage("Büyümenin Finansmanı", "182174850", "303624750", "0")]
    result = compare_fund(plans, rows, NET)
    assert result.problems == []
    [item] = result.items
    assert item.pay is None and item.aralikta is None
    text = describe_fund(item)
    assert "182.174.850-303.624.750 TL" in text and "kullanılan 0 TL" in text
    assert "dışında" not in text and "içinde" not in text


def test_range_amounts_that_contradict_the_plan_share_are_a_problem() -> None:
    plans = [plan("Büyümenin Finansmanı", "10", "15")]
    rows = [range_usage("Büyümenin Finansmanı", "182174850", "303624750", "0")]
    result = compare_fund(plans, rows, NET)
    assert [p.code for p in result.problems] == ["planned_range_mismatch"]

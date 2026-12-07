from decimal import Decimal

from arzname.analysis.izahname import (
    compare_prospectus_to_fund,
    describe_change,
    describe_net,
)
from arzname.schemas import Deger, FonGeliri, FonKullanimDurumu, FonKullanimPlani, Kaynak
from arzname.schemas.izahname import HalkaArzYapisi, IzahnameOzeti
from arzname.validate.language import advice_language_problems

K = Kaynak(belge_id="D", sayfa=1, alinti="q")


def tl(v: str) -> Deger:
    return Deger(deger=Decimal(v), birim="TL", kaynak=K)


def pct(v: str) -> Deger:
    return Deger(deger=Decimal(v), birim="%", kaynak=K)


def plan(name: str, low: str, high: str | None = None) -> FonKullanimPlani:
    return FonKullanimPlani(amac=name, oran_alt=pct(low), oran_ust=pct(high) if high else None)


def usage(name: str, total: str, used: str) -> FonKullanimDurumu:
    return FonKullanimDurumu(amac=name, toplam=tl(total), kullanilan=tl(used))


def summary(plans: list[FonKullanimPlani], net: str = "1000") -> IzahnameOzeti:
    shares = Deger(deger=Decimal(1), birim="adet", kaynak=K)
    return IzahnameOzeti(
        yapi=HalkaArzYapisi(sermaye_artirimi=shares, toplam=shares),
        gelir=FonGeliri(net=tl(net)),
        plan=plans,
    )


def test_usage_is_compared_to_the_prospectus_range() -> None:
    s = summary([plan("Borç", "10", "20"), plan("Yatırım", "80")])
    rows = [usage("Borç", "150", "100"), usage("Yatırım", "850", "0")]
    result = compare_prospectus_to_fund(s, s.plan, rows, FonGeliri(net=tl("1000")))
    inside = {i.amac: i.aralikta for i in result.kullanim.items}
    assert inside == {"Borç": True, "Yatırım": False}  # 15% in 10-20, 85% outside 80
    assert result.degisimler == []


def test_a_range_that_differs_in_the_fund_report_is_listed() -> None:
    s = summary([plan("Borç", "10", "20"), plan("Yatırım", "80")])
    report = [plan("Borç", "10", "30"), plan("Yatırım", "80")]
    result = compare_prospectus_to_fund(s, report, [], FonGeliri(net=tl("1000")))
    assert [c.amac for c in result.degisimler] == ["Borç"]
    assert describe_change(result.degisimler[0]) == (
        "Borç: izahnamedeki plan %10-20, fon kullanım raporundaki plan %10-30."
    )


def test_expected_and_stated_net_income() -> None:
    s = summary([], net="1000")
    result = compare_prospectus_to_fund(s, [], [], FonGeliri(net=tl("950")))
    assert result.net is not None
    assert result.net.fark == Decimal(-50) and result.net.fark_yuzde == Decimal(-5)
    text = describe_net(result.net)
    assert "50 TL (%5,0) az" in text and not advice_language_problems(text)


def test_missing_expected_net_is_a_problem_not_a_guess() -> None:
    s = summary([]).model_copy(update={"gelir": None})
    result = compare_prospectus_to_fund(s, [], [], FonGeliri(net=tl("1")))
    assert result.net is None
    assert [p.code for p in result.problems] == ["expected_net_missing"]

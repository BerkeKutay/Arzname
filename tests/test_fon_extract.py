from decimal import Decimal

import pytest
from pydantic import ValidationError

from arzname.extract.fon import (
    build_income,
    build_plan_rows,
    build_usage_rows,
    parse_percent_range,
)
from arzname.schemas import Deger, FonGeliri, FonKullanimDurumu, FonKullanimPlani, Kaynak
from arzname.schemas.cikti import (
    DegerCikti,
    GelirCikti,
    KullanimSatiriCikti,
    KullanimSayfasiCikti,
    PlanSatiriCikti,
    PlanSayfasiCikti,
)

DOC = "4028328d9b5e6824019b74438c297664"
KAYNAK = Kaynak(belge_id=DOC, sayfa=3, alinti="q")


def pct(value: str) -> Deger:
    return Deger(deger=Decimal(value), birim="%", kaynak=KAYNAK)


def tl(value: str) -> Deger:
    return Deger(deger=Decimal(value), birim="TL", kaynak=KAYNAK)


# --- parse_percent_range -------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("%50 - 60", (Decimal("50"), Decimal("60"))),
        ("%20-25", (Decimal("20"), Decimal("25"))),
        ("%50 – 60", (Decimal("50"), Decimal("60"))),  # en dash
        ("% 20 - %25", (Decimal("20"), Decimal("25"))),
        ("%100", (Decimal("100"), None)),
        ("%22,5", (Decimal("22.5"), None)),
        ("(%22,5)", (Decimal("22.5"), None)),
    ],
)
def test_parses_a_percent_or_a_range(text: str, expected: tuple[Decimal, Decimal | None]) -> None:
    assert parse_percent_range(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "%", "50-60-70"])
def test_unreadable_percent_raises(text: str) -> None:
    with pytest.raises(ValueError):
        parse_percent_range(text)


# --- schemas -------------------------------------------------------------------------


def test_plan_range_must_not_be_upside_down() -> None:
    with pytest.raises(ValidationError):
        FonKullanimPlani(amac="x", oran_alt=pct("60"), oran_ust=pct("50"))


def test_plan_shares_must_be_percentages() -> None:
    with pytest.raises(ValidationError):
        FonKullanimPlani(amac="x", oran_alt=tl("50"))


def test_income_amounts_must_share_one_unit() -> None:
    eur = Deger(deger=Decimal("1"), birim="EUR", kaynak=KAYNAK)
    with pytest.raises(ValidationError):
        FonGeliri(brut=tl("10"), gerceklesen_masraf=tl("1"), net=eur)


def test_usage_amounts_must_share_one_unit() -> None:
    eur = Deger(deger=Decimal("1"), birim="EUR", kaynak=KAYNAK)
    with pytest.raises(ValidationError):
        FonKullanimDurumu(amac="x", toplam=tl("1"), kullanilan=eur, kalan=tl("0"))


# --- build_plan_rows -----------------------------------------------------------------

PLAN_PAGE = PlanSayfasiCikti(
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
    ],
    gelir=GelirCikti(
        birim_metni="TL",
        brut=DegerCikti(
            metin="1.344.000.000",
            alinti="toplam 1.344.000.000-TL brüt nakit girişi sağlanmıştır.",
        ),
        tahmini_masraf=DegerCikti(
            metin="49.384.090", alinti="tahmin edilen 49.384.090-TL tutarındaki masraf"
        ),
        gerceklesen_masraf=DegerCikti(
            metin="42.336.000", alinti="42.336.000-TL olarak gerçekleşmiş"
        ),
        net=DegerCikti(
            metin="1.301.664.000,00", alinti="net 1.301.664.000,00-TL kaynak elde etmiştir."
        ),
    ),
)


def test_plan_rows_become_ranges_with_sources() -> None:
    rows = build_plan_rows(PLAN_PAGE, belge_id=DOC, sayfa=3)
    assert [r.amac for r in rows] == [
        "Makine, ekipman, tesis ve proje yatırımları",
        "Finansal borçluluğun azaltılması",
    ]
    assert rows[0].oran_alt.deger == Decimal("50")
    assert rows[0].oran_ust is not None
    assert rows[0].oran_ust.deger == Decimal("60")
    assert rows[0].oran_alt.kaynak.sayfa == 3
    assert rows[0].oran_alt.kaynak.alinti == PLAN_PAGE.plan_satirlari[0].alinti


def test_single_value_plan_has_no_upper_end() -> None:
    page = PlanSayfasiCikti(
        plan_satirlari=[PlanSatiriCikti(amac="Toplam", oran="%100", alinti="Toplam %100")],
        gelir=None,
    )
    [row] = build_plan_rows(page, belge_id=DOC, sayfa=3)
    assert row.oran_ust is None


# --- build_income --------------------------------------------------------------------


def test_income_amounts_are_read_in_tl() -> None:
    income = build_income(PLAN_PAGE.gelir, belge_id=DOC, sayfa=3)  # type: ignore[arg-type]
    assert income.brut is not None
    assert income.brut.deger == Decimal("1344000000")
    assert income.net.deger == Decimal("1301664000.00")
    assert income.tahmini_masraf is not None
    assert income.tahmini_masraf.deger == Decimal("49384090")
    assert (income.net.olcek, income.net.birim) == ("bir", "TL")
    assert income.net.kaynak.alinti == "net 1.301.664.000,00-TL kaynak elde etmiştir."


def test_income_without_estimated_costs() -> None:
    gelir = PLAN_PAGE.gelir.model_copy(update={"tahmini_masraf": None})  # type: ignore[union-attr]
    assert build_income(gelir, belge_id=DOC, sayfa=3).tahmini_masraf is None


# --- build_usage_rows ----------------------------------------------------------------

ROW_1 = KullanimSatiriCikti(
    amac="Makine, ekipman, tesis ve proje yatırımları",
    pay="%55",
    toplam="715.915.200,00",
    kullanilan="715.915.200,00",
    kalan="0",
    alinti="Makine, ekipman, tesis ve proje yatırımları (%55) 715.915.200,00 715.915.200,00 0",
)
TOTAL = KullanimSatiriCikti(
    amac="Toplam",
    pay=None,
    toplam="1.301.664.000,00",
    kullanilan="1.301.664.000,00",
    kalan="0",
    alinti="Toplam 1.301.664.000,00 1.301.664.000,00 0",
)
USAGE_PAGE = KullanimSayfasiCikti(birim_metni="TL", satirlar=[ROW_1], toplam_satiri=TOTAL)


def test_usage_row_has_amounts_share_and_sources() -> None:
    rows, total = build_usage_rows(USAGE_PAGE, belge_id=DOC, sayfa=4)
    [row] = rows
    assert row.toplam is not None
    assert row.toplam.deger == Decimal("715915200.00")
    assert row.kalan is not None
    assert row.kalan.deger == Decimal("0")
    assert row.pay is not None
    assert row.pay.deger == Decimal("55")
    assert row.pay.birim == "%"
    assert row.toplam.kaynak.sayfa == 4
    assert total is not None
    assert total.toplam is not None
    assert total.toplam.deger == Decimal("1301664000.00")


def test_usage_share_in_parentheses_is_positive_not_negative() -> None:
    # parse_tr_number reads "(...)" as a negative number: the converter must strip them.
    row = ROW_1.model_copy(update={"pay": "(%22,5)"})
    page = KullanimSayfasiCikti(birim_metni="TL", satirlar=[row], toplam_satiri=None)
    [result], _ = build_usage_rows(page, belge_id=DOC, sayfa=4)
    assert result.pay is not None
    assert result.pay.deger == Decimal("22.5")


def test_usage_without_total_row_and_without_share() -> None:
    row = ROW_1.model_copy(update={"pay": None})
    page = KullanimSayfasiCikti(birim_metni="(TL)", satirlar=[row], toplam_satiri=None)
    [result], total = build_usage_rows(page, belge_id=DOC, sayfa=4)
    assert result.pay is None
    assert total is None
    assert result.toplam is not None
    assert result.toplam.birim == "TL"  # the brackets around the unit are ignored


# --- reports with fewer columns (Ekinciler: no "remaining" column, income with only a net) ---


def test_usage_row_without_a_remaining_column_is_built() -> None:
    page = KullanimSayfasiCikti(
        birim_metni="TL",
        satirlar=[
            KullanimSatiriCikti(
                amac="Yenilenebilir Enerji Yatırımları",
                pay="25",
                toplam="429.136.548,25",
                kullanilan="429.136.548,25",
                kalan=None,
                alinti="Yenilenebilir Enerji Yatırımları 25 429.136.548,25 429.136.548,25",
            )
        ],
        toplam_satiri=None,
    )
    [row], _ = build_usage_rows(page, DOC, 6)
    assert row.kalan is None
    assert row.kullanilan.deger == Decimal("429136548.25")


def test_income_with_only_a_net_amount_is_built() -> None:
    gelir = GelirCikti(
        birim_metni="TL",
        brut=None,
        tahmini_masraf=None,
        gerceklesen_masraf=None,
        net=DegerCikti(metin="1.716.546.193,00", alinti="toplam 1.716.546.193,00 TL net gelir"),
    )
    income = build_income(gelir, DOC, 6)
    assert income.brut is None and income.gerceklesen_masraf is None
    assert income.net.deger == Decimal("1716546193.00")


def test_usage_row_with_amount_ranges_is_built() -> None:
    page = KullanimSayfasiCikti(
        birim_metni="TL",
        satirlar=[
            KullanimSatiriCikti(
                amac="Finansal Borçluluğun Azaltılması",
                pay="%15-%25",
                toplam="182.174.850-303.624.750",
                kullanilan="0",
                kalan="182.174.850-303.624.750",
                alinti="Finansal Borçluluğun Azaltılması %15-%25 182.174.850-303.624.750 %0 0",
            )
        ],
        toplam_satiri=None,
    )
    [row], _ = build_usage_rows(page, DOC, 3)
    assert row.toplam is None
    assert row.toplam_alt is not None and row.toplam_ust is not None
    assert row.toplam_alt.deger == Decimal("182174850")
    assert row.toplam_ust.deger == Decimal("303624750")
    assert row.pay is None  # a share range belongs to the plan, not to the usage row
    assert row.kalan is None  # a remaining range is not stored as one amount
    assert row.kullanilan.deger == Decimal("0")

from decimal import Decimal

from arzname.analysis.summary import DISCLAIMER, IpoData, build_summary
from arzname.schemas import (
    Deger,
    FonGeliri,
    FonKullanimDurumu,
    FonKullanimPlani,
    FtrTahmini,
    Gerceklesme,
    Kaynak,
)
from arzname.validate.checks import Problem
from arzname.validate.language import advice_language_problems


def k(doc: str, page: int) -> Kaynak:
    return Kaynak(belge_id=doc, sayfa=page, alinti="q")


def d(n: str, unit: str = "EUR", scale: str = "bin", doc: str = "FTRID", page: int = 41) -> Deger:
    return Deger(
        deger=Decimal(n),
        olcek=scale,  # type: ignore[arg-type]
        birim=unit,  # type: ignore[arg-type]
        kaynak=k(doc, page),
    )


def data(**changes: object) -> IpoData:
    base: dict[str, object] = {
        "sirket": "Örnek A.Ş.",
        "belge_adlari": {"FTRID": "FTR", "GERID": "Gerçekleşme raporu", "FONID": "Fon raporu"},
        "ftr": [
            FtrTahmini(kalem="Net Satışlar", yil=2025, deger=d("100000")),
            FtrTahmini(kalem="Net Satışlar", yil=2026, deger=d("125438")),
            FtrTahmini(kalem="Yıllık büyüme (%)", yil=2026, deger=d("25.4", "%", "bir")),
        ],
        "gerceklesme": [
            Gerceklesme(
                kalem="Net Satışlar",
                donem="01.01.2026-31.03.2026",
                tahmin=d("31360", doc="GERID", page=6),
                gerceklesen=d("31767", doc="GERID", page=6),
                belge_orani=d("101", "%", "bir", doc="GERID", page=6),
            )
        ],
        "planlar": [
            FonKullanimPlani(
                amac="Borç azaltma",
                oran_alt=d("20", "%", "bir", "FONID", 3),
                oran_ust=d("25", "%", "bir", "FONID", 3),
            )
        ],
        "kullanim": [
            FonKullanimDurumu(
                amac="Borç azaltma",
                toplam=d("292874400", "TL", "bir", "FONID", 4),
                kullanilan=d("292874400", "TL", "bir", "FONID", 4),
                kalan=d("0", "TL", "bir", "FONID", 4),
            )
        ],
        "gelir": FonGeliri(
            brut=d("1344000000", "TL", "bir", "FONID", 3),
            gerceklesen_masraf=d("42336000", "TL", "bir", "FONID", 3),
            net=d("1301664000", "TL", "bir", "FONID", 3),
        ),
        "belgeler_arasi_eslesen": ["Net Satışlar 2026"],
        "notlar": [Problem("growth_mismatch", "2029: the table says growth 10.2%")],
    }
    base.update(changes)
    return IpoData(**base)  # type: ignore[arg-type]


def test_summary_has_the_title_and_the_no_advice_notice() -> None:
    text = build_summary(data())
    assert text.startswith("# Örnek A.Ş. — halka arz belgeleri özeti")
    assert "yatırım tavsiyesi değildir" in text


def test_ftr_table_has_years_values_and_source() -> None:
    text = build_summary(data())
    assert "| Kalem | 2025 | 2026 | Kaynak |" in text
    assert "| Net Satışlar (Bin EUR) | 100.000 | 125.438 | FTR s. 41 |" in text
    assert "| Yıllık büyüme (%) | - | %25,4 | FTR s. 41 |" in text


def test_realization_and_fund_sections_carry_their_sources() -> None:
    text = build_summary(data())
    assert "gerçekleşme oranı %101,3 (belgede %101)" in text
    assert "Gerçekleşme raporu s. 6" in text
    assert "hesaplanan pay %22,5" in text
    assert "Fon raporu s. 4" in text


def test_legend_maps_short_names_to_document_ids() -> None:
    text = build_summary(data())
    assert "- FTR: FTRID" in text
    assert "- Fon raporu: FONID" in text


def test_cross_document_matches_are_listed() -> None:
    assert "Net Satışlar 2026" in build_summary(data())


def test_notes_list_every_problem_with_its_code() -> None:
    assert "- `growth_mismatch`: 2029: the table says growth 10.2%" in build_summary(data())


def test_no_notes_says_so_instead_of_leaving_the_section_empty() -> None:
    assert "Otomatik kontrollerde sorun bulunmadı." in build_summary(data(notlar=[]))


def test_the_summary_passes_the_advice_language_scan() -> None:
    assert advice_language_problems(build_summary(data()).replace(DISCLAIMER, "")) == []


def test_a_missing_part_is_stated_not_hidden() -> None:
    text = build_summary(data(gerceklesme=[]))
    assert "Bu belge türünden veri yok." in text


def test_rows_with_the_same_label_stay_separate_rows() -> None:
    # Reports repeat labels such as "Yıllık Büyüme" under several rows; they must not merge.
    ftr = [
        FtrTahmini(kalem="Net Satışlar", yil=2025, deger=d("100")),
        FtrTahmini(kalem="Net Satışlar", yil=2026, deger=d("110")),
        FtrTahmini(kalem="Yıllık Büyüme", yil=2025, deger=d("1.5", "%", "bir")),
        FtrTahmini(kalem="Yıllık Büyüme", yil=2026, deger=d("10", "%", "bir")),
        FtrTahmini(kalem="FAVÖK", yil=2025, deger=d("5")),
        FtrTahmini(kalem="FAVÖK", yil=2026, deger=d("9")),
        FtrTahmini(kalem="Yıllık Büyüme", yil=2025, deger=d("7", "%", "bir")),
        FtrTahmini(kalem="Yıllık Büyüme", yil=2026, deger=d("80", "%", "bir")),
    ]
    text = build_summary(data(ftr=ftr))
    growth_rows = [line for line in text.splitlines() if line.startswith("| Yıllık Büyüme")]
    assert len(growth_rows) == 2
    assert "%10" in growth_rows[0] and "%80" in growth_rows[1]


def test_day_rows_show_no_currency() -> None:
    ftr = [FtrTahmini(kalem="Ort. Ödeme Süresi (Gün)", yil=2026, deger=d("40", "gün", "bir"))]
    text = build_summary(data(ftr=ftr))
    assert "| Ort. Ödeme Süresi (Gün) | 40 |" in text

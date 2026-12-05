"""One Markdown page per IPO that joins the three document types.

Every number has a source column or a source in brackets: short document name and PDF page.
The text only repeats what the documents say and compares them; it carries no judgement
(CLAUDE.md section 2). A part with no data says so instead of disappearing.
"""

from dataclasses import dataclass, field

from arzname.analysis.fon import compare_fund, describe_fund
from arzname.analysis.format import tr, tr_amount
from arzname.analysis.gerceklesme import compare, describe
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

NO_DATA = "Bu belge türünden veri yok."
# The only place where the word "tavsiye" is allowed: it says the page is NOT advice.
DISCLAIMER = (
    "Bu özet yalnızca belgelerde yazanları aktarır ve belgeleri birbiriyle karşılaştırır; "
    "yatırım tavsiyesi değildir. Oran ve farklar bizim hesabımızdır, belgedeki oranlar "
    "ayrıca belirtilmiştir. Sayfa numaraları PDF sayfa sırasıdır."
)


@dataclass
class IpoData:
    sirket: str
    belge_adlari: dict[str, str]  # document id -> short name shown in the text
    ftr: list[FtrTahmini] = field(default_factory=list)
    gerceklesme: list[Gerceklesme] = field(default_factory=list)
    planlar: list[FonKullanimPlani] = field(default_factory=list)
    kullanim: list[FonKullanimDurumu] = field(default_factory=list)
    gelir: FonGeliri | None = None
    belgeler_arasi_eslesen: list[str] = field(default_factory=list)
    notlar: list[Problem] = field(default_factory=list)  # every problem found by the checks


def _source(kaynak: Kaynak, names: dict[str, str]) -> str:
    return f"{names.get(kaynak.belge_id, kaynak.belge_id)} s. {kaynak.sayfa}"


def _cell(value: Deger) -> str:
    return f"%{tr(value.deger)}" if value.birim == "%" else tr_amount(value.deger)


def _label(item: FtrTahmini) -> str:
    value = item.deger
    if value.birim in ("%", "gün"):
        return item.kalem
    scale = "" if value.olcek == "bir" else value.olcek.capitalize() + " "
    return f"{item.kalem} ({scale}{value.birim})"


def _ftr_section(data: IpoData) -> list[str]:
    if not data.ftr:
        return [NO_DATA]
    years = sorted({f.yil for f in data.ftr})
    # Items arrive row by row. A repeated label (reports print "Yıllık Büyüme" under several
    # rows) starts a new row as soon as a year repeats; rows must never merge silently.
    rows: list[tuple[str, dict[int, FtrTahmini]]] = []
    for item in data.ftr:
        label = _label(item)
        if rows and rows[-1][0] == label and item.yil not in rows[-1][1]:
            rows[-1][1][item.yil] = item
        else:
            rows.append((label, {item.yil: item}))
    lines = [
        "| Kalem | " + " | ".join(str(y) for y in years) + " | Kaynak |",
        "| --- |" + " ---: |" * len(years) + " --- |",
    ]
    for label, by_year in rows:
        cells = [_cell(by_year[y].deger) if y in by_year else "-" for y in years]
        source = _source(next(iter(by_year.values())).deger.kaynak, data.belge_adlari)
        lines.append(f"| {label} | " + " | ".join(cells) + f" | {source} |")
    return lines


def _realization_section(data: IpoData) -> list[str]:
    if not data.gerceklesme:
        return [NO_DATA]
    return [
        f"- {describe(compare(row))} ({_source(row.tahmin.kaynak, data.belge_adlari)})"
        for row in data.gerceklesme
    ]


def _fund_section(data: IpoData) -> tuple[list[str], list[Problem]]:
    if data.gelir is None or not data.planlar or not data.kullanim:
        return [NO_DATA], []
    names = data.belge_adlari
    income = data.gelir
    unit = income.net.birim
    parts = []
    if income.brut is not None:
        parts.append(f"brüt {tr_amount(income.brut.deger)} {unit}")
    if income.gerceklesen_masraf is not None:
        parts.append(f"gerçekleşen masraf {tr_amount(income.gerceklesen_masraf.deger)} {unit}")
    parts.append(f"net {tr_amount(income.net.deger)} {unit}")
    lines = [f"- Gelir: {', '.join(parts)} ({_source(income.net.kaynak, names)})"]
    result = compare_fund(data.planlar, data.kullanim, income)
    by_name = {r.amac: r for r in data.kullanim}
    for item in result.items:
        source = _source(by_name[item.amac].kullanilan.kaynak, names)
        lines.append(f"- {describe_fund(item)} ({source})")
    return lines, result.problems


def build_summary(data: IpoData) -> str:
    fund_lines, fund_problems = _fund_section(data)
    notes = [*data.notlar, *fund_problems]
    cross = ", ".join(data.belgeler_arasi_eslesen) or "karşılaştırılan ortak kalem yok"

    out = [
        f"# {data.sirket} — halka arz belgeleri özeti",
        "",
        DISCLAIMER,
        "",
        "## Fiyat tespit raporu: yıllık tahminler",
        "",
        *_ftr_section(data),
        "",
        "## Varsayım gerçekleşme raporu: tahmin ve gerçekleşen",
        "",
        *_realization_section(data),
        "",
        "## Fon kullanımı: plan ve gerçekleşen",
        "",
        *fund_lines,
        "",
        "## Belgeler arası karşılaştırma",
        "",
        f"İki belgede aynı olan kalemler: {cross}.",
        "",
        "## Kontrol notları",
        "",
        *(
            [f"- `{p.code}`: {p.message}" for p in notes]
            if notes
            else ["Otomatik kontrollerde sorun bulunmadı."]
        ),
        "",
        "## Belgeler",
        "",
        *[f"- {name}: {doc_id}" for doc_id, name in data.belge_adlari.items()],
        "",
    ]
    return "\n".join(out)

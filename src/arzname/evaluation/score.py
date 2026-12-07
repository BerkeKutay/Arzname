"""Scoring of an extraction against a hand-checked answer key (CLAUDE.md section 8).

An answer key ("gold file") stores the cells exactly as printed in the document. We turn
it into numbers with the SAME builders the extractors use, so only the reading of the
document is tested, not the number parser (which has its own unit tests).

Every value becomes one `Cell` under a string key such as "net satışlar|2027". A key that
the gold has and the extraction lacks is "missing"; a different value is "wrong"; a key
only the extraction has is "extra" (reported, but it does not change the accuracy).
"""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from arzname.extract.fon import (
    build_income,
    build_plan_rows,
    build_usage_rows,
    parse_percent_range,
)
from arzname.extract.ftr import build_forecasts
from arzname.extract.gerceklesme import build_rows
from arzname.schemas import (
    Deger,
    FonGeliri,
    FonKullanimDurumu,
    FonKullanimPlani,
    FtrTahmini,
    Gerceklesme,
)
from arzname.schemas.cikti import (
    FtrTablosuCikti,
    KullanimSayfasiCikti,
    PlanSayfasiCikti,
    TabloCikti,
)
from arzname.schemas.izahname import IzahnameOzeti
from arzname.utils.numbers import parse_tr_number


@dataclass(frozen=True)
class Cell:
    deger: Decimal
    olcek: str
    birim: str


Flat = dict[str, Cell]


@dataclass
class Score:
    total: int
    correct: list[str] = field(default_factory=list)
    wrong: list[tuple[str, Cell, Cell]] = field(default_factory=list)  # key, gold, got
    missing: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        return len(self.correct) / self.total if self.total else 1.0


def norm_label(text: str) -> str:
    lowered = text.replace("İ", "i").replace("I", "ı").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", lowered).split())


def _cell(value: Deger) -> Cell:
    return Cell(value.deger, value.olcek, value.birim)


ABSENT = Cell(Decimal(0), "-", "not stated")  # shown as the gold value of an absent key


def score(gold: Flat, got: Flat, absent: Sequence[str] = ()) -> Score:
    """Compare the values. `absent` lists keys the document does NOT state: a value for one of
    them is wrong (it was invented or computed), no value is correct."""
    result = Score(total=len(gold) + len(absent))
    for key in absent:
        if key in got:
            result.wrong.append((key, ABSENT, got[key]))
        else:
            result.correct.append(key)
    for key, wanted in gold.items():
        if key not in got:
            result.missing.append(key)
        elif got[key] == wanted:
            result.correct.append(key)
        else:
            result.wrong.append((key, wanted, got[key]))
    result.extra = [key for key in got if key not in gold and key not in absent]
    return result


# --- flattening: one string key per value --------------------------------------------------


def flat_ftr(forecasts: list[FtrTahmini]) -> Flat:
    flat: Flat = {}
    for f in forecasts:  # a label may repeat in a table: the first row wins (table order)
        flat.setdefault(f"{norm_label(f.kalem)}|{f.yil}", _cell(f.deger))
    return flat


def flat_realization(rows: list[Gerceklesme]) -> Flat:
    flat: Flat = {}
    for row in rows:
        name = norm_label(row.kalem)
        flat.setdefault(f"{name}|tahmin", _cell(row.tahmin))
        flat.setdefault(f"{name}|gerceklesen", _cell(row.gerceklesen))
        if row.belge_orani is not None:
            flat.setdefault(f"{name}|oran", _cell(row.belge_orani))
        if row.yillik_tahmin is not None:
            flat.setdefault(f"{name}|yillik", _cell(row.yillik_tahmin))
    return flat


def flat_fund(
    plans: list[FonKullanimPlani],
    income: FonGeliri | None,
    rows: list[FonKullanimDurumu],
    total: FonKullanimDurumu | None,
) -> Flat:
    flat: Flat = {}
    for plan in plans:
        name = norm_label(plan.amac)
        flat[f"plan|{name}|alt"] = _cell(plan.oran_alt)
        if plan.oran_ust is not None:
            flat[f"plan|{name}|ust"] = _cell(plan.oran_ust)
    if income is not None:
        for field_name in ("brut", "tahmini_masraf", "gerceklesen_masraf", "net"):
            value = getattr(income, field_name)
            if value is not None:
                flat[f"gelir|{field_name}"] = _cell(value)
    for row in rows + ([total] if total is not None else []):
        name = "toplam satırı" if row is total else norm_label(row.amac)
        for field_name in ("pay", "toplam", "toplam_alt", "toplam_ust", "kullanilan", "kalan"):
            value = getattr(row, field_name)
            if value is not None:
                flat[f"kullanim|{name}|{field_name}"] = _cell(value)
    return flat


_STRUCTURE_UNITS = {
    "sermaye_artirimi": "adet",
    "ortak_satisi": "adet",
    "toplam": "adet",
    "halka_aciklik_oncesi": "%",
    "halka_aciklik_sonrasi": "%",
    "sirket_maliyeti": "TL",
    "fiyat": "TL",
}


def flat_izahname(summary: IzahnameOzeti) -> Flat:
    flat: Flat = {}
    for name in _STRUCTURE_UNITS:
        value = getattr(summary.yapi, name)
        if value is not None:
            flat[f"yapi|{name}"] = _cell(value)
    if summary.gelir is not None:
        for name in ("brut", "net"):
            value = getattr(summary.gelir, name)
            if value is not None:
                flat[f"gelir|{name}"] = _cell(value)
    for plan in summary.plan:
        name = norm_label(plan.amac)
        flat[f"plan|{name}|alt"] = _cell(plan.oran_alt)
        if plan.oran_ust is not None:
            flat[f"plan|{name}|ust"] = _cell(plan.oran_ust)
    return flat


def _gold_izahname(raw: dict[str, Any]) -> tuple[Flat, tuple[str, ...]]:
    """The key of an izahname: cells as printed ("49.000.000", "28,00", "30 – 40")."""
    flat: Flat = {}
    for name, text in raw.get("yapi", {}).items():
        flat[f"yapi|{name}"] = Cell(parse_tr_number(text), "bir", _STRUCTURE_UNITS[name])
    for name, text in raw.get("gelir", {}).items():
        flat[f"gelir|{name}"] = Cell(parse_tr_number(text), "bir", "TL")
    for row in raw.get("plan", []):
        low, high = parse_percent_range(row["oran"])
        name = norm_label(row["amac"])
        flat[f"plan|{name}|alt"] = Cell(low, "bir", "%")
        if high is not None:
            flat[f"plan|{name}|ust"] = Cell(high, "bir", "%")
    return flat, tuple(raw.get("absent", []))


# --- the answer keys -----------------------------------------------------------------------


@dataclass(frozen=True)
class GoldDoc:
    ipo: str
    kind: str  # "ftr", "realization" or "fund"
    belge_id: str
    pages: tuple[int, ...]  # ftr/realization: one page; fund: plan page, usage page
    raw: dict[str, Any]
    values: Flat
    absent: tuple[str, ...] = ()  # keys the document does not state


def load_gold(path: Path) -> GoldDoc:
    raw = json.loads(path.read_text(encoding="utf-8"))
    kind, belge_id = raw["kind"], raw["belge_id"]
    pages: tuple[int, ...]
    if kind == "ftr":
        table = FtrTablosuCikti(
            birim_metni=raw["birim_metni"], yillar=raw["yillar"], satirlar=raw["satirlar"]
        )
        values = flat_ftr(build_forecasts(table, belge_id, raw["sayfa"]))
        pages = (raw["sayfa"],)
    elif kind == "realization":
        real = TabloCikti(
            olcek_birim_metni=raw["olcek_birim_metni"],
            kosul=raw["kosul"],
            donem=raw["donem"],
            satirlar=raw["satirlar"],
        )
        values = flat_realization(build_rows(real, belge_id, raw["sayfa"]))
        pages = (raw["sayfa"],)
    elif kind == "fund":
        plan_page = PlanSayfasiCikti(**raw["plan"])
        usage_page = KullanimSayfasiCikti(**raw["usage"])
        plans = build_plan_rows(plan_page, belge_id, raw["plan_sayfa"])
        income_page = raw.get("income_sayfa", raw["plan_sayfa"])  # income may be on its own page
        income = build_income(plan_page.gelir, belge_id, income_page) if plan_page.gelir else None
        rows, total = build_usage_rows(usage_page, belge_id, raw["usage_sayfa"])
        values = flat_fund(plans, income, rows, total)
        pages = (raw["plan_sayfa"], raw["usage_sayfa"])
        if "income_sayfa" in raw:
            pages += (raw["income_sayfa"],)
    elif kind == "izahname":
        values, absent = _gold_izahname(raw)
        return GoldDoc(raw["ipo"], kind, belge_id, tuple(raw["pages"]), raw, values, absent)
    else:
        raise ValueError(f"Unknown gold kind: {kind!r}")
    return GoldDoc(raw["ipo"], kind, belge_id, pages, raw, values)

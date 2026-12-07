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
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from arzname.extract.fon import build_income, build_plan_rows, build_usage_rows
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


def score(gold: Flat, got: Flat) -> Score:
    result = Score(total=len(gold))
    for key, wanted in gold.items():
        if key not in got:
            result.missing.append(key)
        elif got[key] == wanted:
            result.correct.append(key)
        else:
            result.wrong.append((key, wanted, got[key]))
    result.extra = [key for key in got if key not in gold]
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


# --- the answer keys -----------------------------------------------------------------------


@dataclass(frozen=True)
class GoldDoc:
    ipo: str
    kind: str  # "ftr", "realization" or "fund"
    belge_id: str
    pages: tuple[int, ...]  # ftr/realization: one page; fund: plan page, usage page
    raw: dict[str, Any]
    values: Flat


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
    else:
        raise ValueError(f"Unknown gold kind: {kind!r}")
    return GoldDoc(raw["ipo"], kind, belge_id, pages, raw, values)

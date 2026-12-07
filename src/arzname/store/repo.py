"""Save and load extraction results. The rest of the code talks Pydantic; only this file
knows the table layout.

`save_*` replaces what was stored for that document before, so a re-run never duplicates
rows. They only add to the session: the caller commits.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from arzname.llm.log import read_calls
from arzname.schemas import (
    Deger,
    FonGeliri,
    FonKullanimDurumu,
    FonKullanimPlani,
    FtrTahmini,
    Gerceklesme,
    Kaynak,
)
from arzname.schemas.izahname import HalkaArzYapisi, IzahnameOzeti
from arzname.status import Durum, can_move
from arzname.store.models import Document, Ipo, LlmCall, Record, Value
from arzname.validate.checks import Problem

# --- IPOs and documents --------------------------------------------------------------


def get_or_create_ipo(session: Session, ticker: str, company: str, broker: str | None) -> Ipo:
    ipo = session.scalars(select(Ipo).where(Ipo.ticker == ticker)).one_or_none()
    if ipo is None:
        ipo = Ipo(ticker=ticker, company=company, broker=broker)
        session.add(ipo)
        session.flush()
    return ipo


def register_document(
    session: Session, document_id: str, ipo: Ipo, kind: str, notification_id: str | None = None
) -> Document:
    """Add a document in status `yeni`. A document that is already known is returned as it is."""
    row = session.get(Document, document_id)
    if row is None:
        row = Document(
            id=document_id,
            ipo_id=ipo.id,
            kind=kind,
            notification_id=notification_id,
            status=Durum.YENI.value,
            attempts=0,
            problems="[]",
        )
        session.add(row)
        session.flush()
    return row


def get_document(session: Session, document_id: str) -> Document:
    return session.get_one(Document, document_id)


def reset_document(session: Session, document_id: str) -> None:
    """Start a document over (for a deliberate re-run): status yeni, no attempts, no problems."""
    row = get_document(session, document_id)
    row.status, row.attempts, row.problems = Durum.YENI.value, 0, "[]"


def set_status(
    session: Session,
    document_id: str,
    status: Durum,
    attempts: int | None = None,
    problems: Sequence[Problem] | None = None,
) -> None:
    """Move a document to a new status. Skipping steps is refused (see status.can_move)."""
    row = get_document(session, document_id)
    current = Durum(row.status)
    if current != status and not can_move(current, status):
        raise ValueError(f"A document cannot go from {current.value} to {status.value}")
    row.status = status.value
    if attempts is not None:
        row.attempts = attempts
    if problems is not None:
        row.problems = json.dumps(
            [{"code": p.code, "message": p.message} for p in problems], ensure_ascii=False
        )


# --- values <-> rows -----------------------------------------------------------------


def _to_row(field_name: str, value: Deger) -> Value:
    return Value(
        field=field_name,
        deger=str(value.deger),
        olcek=value.olcek,
        birim=value.birim,
        kosul=value.kosul,
        belge_id=value.kaynak.belge_id,
        sayfa=value.kaynak.sayfa,
        alinti=value.kaynak.alinti,
    )


def _to_deger(row: Value) -> Deger:
    return Deger(
        deger=Decimal(row.deger),
        olcek=row.olcek,  # type: ignore[arg-type]
        birim=row.birim,  # type: ignore[arg-type]
        kosul=row.kosul,
        kaynak=Kaynak(belge_id=row.belge_id, sayfa=row.sayfa, alinti=row.alinti),
    )


def _replace(session: Session, document_id: str, kinds: Sequence[str]) -> None:
    for old in session.scalars(
        select(Record).where(Record.document_id == document_id, Record.kind.in_(kinds))
    ):
        session.delete(old)
    session.flush()


def _add(
    session: Session,
    document_id: str,
    kind: str,
    position: int,
    label: str,
    values: Mapping[str, Deger | None],
    yil: int | None = None,
    donem: str | None = None,
) -> None:
    record = Record(
        document_id=document_id, kind=kind, position=position, label=label, yil=yil, donem=donem
    )
    record.values = [_to_row(name, value) for name, value in values.items() if value is not None]
    session.add(record)


def _records(
    session: Session, document_id: str, kind: str
) -> list[tuple[Record, dict[str, Deger]]]:
    records = session.scalars(
        select(Record)
        .where(Record.document_id == document_id, Record.kind == kind)
        .order_by(Record.position)
    )
    return [(r, {v.field: _to_deger(v) for v in r.values}) for r in records]


# --- FTR -----------------------------------------------------------------------------


def save_ftr(session: Session, document_id: str, items: Sequence[FtrTahmini]) -> None:
    _replace(session, document_id, ["ftr"])
    for position, item in enumerate(items):
        _add(session, document_id, "ftr", position, item.kalem, {"deger": item.deger}, yil=item.yil)


def load_ftr(session: Session, document_id: str) -> list[FtrTahmini]:
    return [
        FtrTahmini(kalem=r.label, yil=cast(int, r.yil), deger=v["deger"])
        for r, v in _records(session, document_id, "ftr")
    ]


# --- realization ---------------------------------------------------------------------


def save_realization(session: Session, document_id: str, rows: Sequence[Gerceklesme]) -> None:
    _replace(session, document_id, ["realization"])
    for position, row in enumerate(rows):
        values = {
            "tahmin": row.tahmin,
            "gerceklesen": row.gerceklesen,
            "belge_orani": row.belge_orani,
            "yillik_tahmin": row.yillik_tahmin,
        }
        _add(session, document_id, "realization", position, row.kalem, values, donem=row.donem)


def load_realization(session: Session, document_id: str) -> list[Gerceklesme]:
    return [
        Gerceklesme(
            kalem=r.label,
            donem=cast(str, r.donem),
            tahmin=v["tahmin"],
            gerceklesen=v["gerceklesen"],
            belge_orani=v.get("belge_orani"),
            yillik_tahmin=v.get("yillik_tahmin"),
        )
        for r, v in _records(session, document_id, "realization")
    ]


# --- fund report ---------------------------------------------------------------------

_INCOME_LABEL = "Halka arz geliri"


@dataclass
class FundData:
    plans: list[FonKullanimPlani] = field(default_factory=list)
    income: FonGeliri | None = None
    usage: list[FonKullanimDurumu] = field(default_factory=list)


def save_fund(
    session: Session,
    document_id: str,
    plans: Sequence[FonKullanimPlani],
    income: FonGeliri | None,
    usage: Sequence[FonKullanimDurumu],
) -> None:
    _replace(session, document_id, ["fund_plan", "fund_income", "fund_usage"])
    for position, plan in enumerate(plans):
        values = {"oran_alt": plan.oran_alt, "oran_ust": plan.oran_ust}
        _add(session, document_id, "fund_plan", position, plan.amac, values)
    if income is not None:
        values = {
            "brut": income.brut,
            "tahmini_masraf": income.tahmini_masraf,
            "gerceklesen_masraf": income.gerceklesen_masraf,
            "net": income.net,
        }
        _add(session, document_id, "fund_income", 0, _INCOME_LABEL, values)
    for position, row in enumerate(usage):
        values = {
            "pay": row.pay,
            "toplam": row.toplam,
            "toplam_alt": row.toplam_alt,
            "toplam_ust": row.toplam_ust,
            "kullanilan": row.kullanilan,
            "kalan": row.kalan,
        }
        _add(session, document_id, "fund_usage", position, row.amac, values)


def load_fund(session: Session, document_id: str) -> FundData:
    plans = [
        FonKullanimPlani(amac=r.label, oran_alt=v["oran_alt"], oran_ust=v.get("oran_ust"))
        for r, v in _records(session, document_id, "fund_plan")
    ]
    income_rows = _records(session, document_id, "fund_income")
    income = None
    if income_rows:
        v = income_rows[0][1]
        income = FonGeliri(
            brut=v.get("brut"),
            tahmini_masraf=v.get("tahmini_masraf"),
            gerceklesen_masraf=v.get("gerceklesen_masraf"),
            net=v["net"],
        )
    usage: list[FonKullanimDurumu] = []
    for r, v in _records(session, document_id, "fund_usage"):
        fields: dict[str, Any] = {
            name: v.get(name) for name in ("pay", "toplam", "toplam_alt", "toplam_ust", "kalan")
        }
        usage.append(FonKullanimDurumu(amac=r.label, kullanilan=v["kullanilan"], **fields))
    return FundData(plans=plans, income=income, usage=usage)


# --- prospectus (izahname) offering summary ------------------------------------------

_STRUCTURE_LABEL = "Halka arz yapısı"
_INCOME_FIELDS = ("brut", "net")
_STRUCTURE_FIELDS = (
    "sermaye_artirimi",
    "ortak_satisi",
    "toplam",
    "halka_aciklik_oncesi",
    "halka_aciklik_sonrasi",
    "sirket_maliyeti",
    "fiyat",
)


def save_izahname(session: Session, document_id: str, summary: IzahnameOzeti) -> None:
    _replace(session, document_id, ["izahname_yapi", "izahname_gelir", "izahname_plan"])
    structure = {name: getattr(summary.yapi, name) for name in _STRUCTURE_FIELDS}
    _add(session, document_id, "izahname_yapi", 0, _STRUCTURE_LABEL, structure)
    if summary.gelir is not None:
        income = {"brut": summary.gelir.brut, "net": summary.gelir.net}
        _add(session, document_id, "izahname_gelir", 0, "Halka arz geliri", income)
    for position, plan in enumerate(summary.plan):
        values = {"oran_alt": plan.oran_alt, "oran_ust": plan.oran_ust}
        _add(session, document_id, "izahname_plan", position, plan.amac, values)


def load_izahname(session: Session, document_id: str) -> IzahnameOzeti | None:
    """The stored summary of a prospectus, or None if nothing was saved for this document."""
    structure_rows = _records(session, document_id, "izahname_yapi")
    if not structure_rows:
        return None
    v = structure_rows[0][1]
    yapi = HalkaArzYapisi(
        sermaye_artirimi=v["sermaye_artirimi"],
        toplam=v["toplam"],
        **{
            name: v.get(name)
            for name in _STRUCTURE_FIELDS
            if name not in ("sermaye_artirimi", "toplam")
        },
    )
    income_rows = _records(session, document_id, "izahname_gelir")
    income = None
    if income_rows:
        g = income_rows[0][1]
        income = FonGeliri(brut=g.get("brut"), net=g["net"])
    plans = [
        FonKullanimPlani(amac=r.label, oran_alt=p["oran_alt"], oran_ust=p.get("oran_ust"))
        for r, p in _records(session, document_id, "izahname_plan")
    ]
    return IzahnameOzeti(yapi=yapi, gelir=income, plan=plans)


# --- LLM call log --------------------------------------------------------------------


def import_llm_calls(session: Session, log_path: Path) -> int:
    """Copy the JSON Lines call log into the `llm_call` table. Lines already there are skipped.
    Returns the number of new rows."""
    known = {
        (c.time.replace(tzinfo=None), c.model, c.prompt, c.document_id, c.input_tokens)
        for c in session.scalars(select(LlmCall))
    }
    added = 0
    for call in read_calls(log_path):
        key = (
            call.timestamp.replace(tzinfo=None),
            call.model,
            call.prompt_file,
            call.document_id,
            call.input_tokens,
        )
        if key in known:
            continue
        session.add(
            LlmCall(
                time=call.timestamp,
                provider=call.provider,
                model=call.model,
                prompt=call.prompt_file,
                input_tokens=call.input_tokens,
                output_tokens=call.output_tokens,
                cost_usd=None if call.cost_usd is None else str(call.cost_usd),
                seconds=call.duration_seconds,
                document_id=call.document_id,
            )
        )
        known.add(key)
        added += 1
    session.flush()
    return added

from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
from arzname.status import Durum
from arzname.store.db import create_all, make_engine
from arzname.store.models import Value
from arzname.store.repo import (
    get_document,
    get_or_create_ipo,
    load_ftr,
    load_fund,
    load_izahname,
    load_realization,
    register_document,
    save_ftr,
    save_fund,
    save_izahname,
    save_realization,
    set_status,
)
from arzname.validate.checks import Problem

DOC = "4028328c9ec11d3d019efffe1d17505f"
K = Kaynak(belge_id=DOC, sayfa=5, alinti="Net Satışlar 100")


def tl(value: str, scale: str = "bir") -> Deger:
    return Deger(deger=Decimal(value), olcek=scale, birim="TL", kaynak=K)  # type: ignore[arg-type]


def pct(value: str) -> Deger:
    return Deger(deger=Decimal(value), birim="%", kaynak=K)


@pytest.fixture
def engine() -> Engine:
    engine = make_engine("sqlite://")  # in memory
    create_all(engine)
    return engine


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def document(session: Session) -> str:
    ipo = get_or_create_ipo(session, ticker="ISVEA", company="İsvea Seramik", broker="Halk")
    register_document(session, DOC, ipo, kind="ftr")
    return DOC


# --- IPOs and documents --------------------------------------------------------------


def test_ipo_is_created_once(session: Session) -> None:
    first = get_or_create_ipo(session, ticker="ISVEA", company="İsvea Seramik", broker=None)
    second = get_or_create_ipo(session, ticker="ISVEA", company="İsvea Seramik", broker=None)
    assert first.id == second.id


def test_a_new_document_starts_as_yeni(session: Session, document: str) -> None:
    row = get_document(session, document)
    assert row.status == Durum.YENI.value
    assert row.attempts == 0


def test_status_attempts_and_problems_are_stored(session: Session, document: str) -> None:
    problems = [Problem(code="growth_mismatch", message="Büyüme uyuşmuyor")]
    set_status(session, document, Durum.INDIRILDI)
    set_status(session, document, Durum.ELLE_BAKILACAK, attempts=3, problems=problems)
    row = get_document(session, document)
    assert row.status == "elle_bakilacak"
    assert row.attempts == 3
    assert "growth_mismatch" in row.problems


def test_a_status_cannot_skip_steps(session: Session, document: str) -> None:
    with pytest.raises(ValueError):
        set_status(session, document, Durum.DOGRULANDI)  # yeni -> dogrulandi


# --- FTR ----------------------------------------------------------------------------


def test_ftr_forecasts_round_trip(session: Session, document: str) -> None:
    items = [
        FtrTahmini(kalem="Net Satışlar", yil=2027, deger=tl("4486286369")),
        FtrTahmini(kalem="Brüt Kar Marjı", yil=2027, deger=pct("32.8")),
        FtrTahmini(kalem="Net Satışlar", yil=2028, deger=tl("6043.8", "milyon")),
    ]
    save_ftr(session, document, items)
    session.commit()
    assert load_ftr(session, document) == items  # same order, same exact decimals, same sources


def test_saving_again_replaces_the_old_rows(session: Session, document: str) -> None:
    save_ftr(session, document, [FtrTahmini(kalem="A", yil=2027, deger=tl("1"))])
    save_ftr(session, document, [FtrTahmini(kalem="B", yil=2028, deger=tl("2"))])
    session.commit()
    assert [i.kalem for i in load_ftr(session, document)] == ["B"]
    assert len(session.scalars(select(Value)).all()) == 1


# --- realization --------------------------------------------------------------------


def test_realization_round_trip_with_optional_values(session: Session, document: str) -> None:
    rows = [
        Gerceklesme(
            kalem="Net Satışlar",
            donem="01.01-30.06.2026",
            tahmin=tl("1643011808"),
            gerceklesen=tl("1230746204"),
            belge_orani=pct("74.9"),
            yillik_tahmin=tl("3286023616"),
        ),
        Gerceklesme(
            kalem="Brüt Kar", donem="01.01-30.06.2026", tahmin=tl("5"), gerceklesen=tl("4")
        ),
    ]
    save_realization(session, document, rows)
    session.commit()
    assert load_realization(session, document) == rows


# --- fund ---------------------------------------------------------------------------


def test_fund_round_trip_with_ranges_and_missing_values(session: Session, document: str) -> None:
    plans = [FonKullanimPlani(amac="Borç", oran_alt=pct("15"), oran_ust=pct("25"))]
    income = FonGeliri(net=tl("1214499000"))
    usage = [
        FonKullanimDurumu(
            amac="Borç", toplam_alt=tl("182174850"), toplam_ust=tl("303624750"), kullanilan=tl("0")
        ),
        FonKullanimDurumu(
            amac="Makine",
            pay=pct("10"),
            toplam=tl("176864899.44"),
            kullanilan=tl("105934818.98"),
            kalan=tl("70930080.46"),
        ),
    ]
    save_fund(session, document, plans=plans, income=income, usage=usage)
    session.commit()
    loaded = load_fund(session, document)
    assert loaded.plans == plans
    assert loaded.income == income
    assert loaded.usage == usage


def test_fund_without_income_loads_none(session: Session, document: str) -> None:
    save_fund(session, document, plans=[], income=None, usage=[])
    session.commit()
    assert load_fund(session, document).income is None


def adet(value: str) -> Deger:
    return Deger(deger=Decimal(value), birim="adet", kaynak=K)


def test_izahname_round_trip_with_optional_values(session: Session, document: str) -> None:
    summary = IzahnameOzeti(
        yapi=HalkaArzYapisi(
            sermaye_artirimi=adet("49000000"),
            ortak_satisi=adet("21000000"),
            toplam=adet("70000000"),
            halka_aciklik_sonrasi=pct("28.00"),
            sirket_maliyeti=tl("131207606"),
            fiyat=tl("38.60"),
        ),
        gelir=FonGeliri(brut=tl("1891400000"), net=tl("1760192394")),
        plan=[
            FonKullanimPlani(amac="Borç", oran_alt=pct("10")),
            FonKullanimPlani(amac="Yatırım", oran_alt=pct("30"), oran_ust=pct("40")),
        ],
    )
    save_izahname(session, document, summary)
    session.commit()
    assert load_izahname(session, document) == summary


def test_izahname_save_replaces_and_missing_loads_none(session: Session, document: str) -> None:
    assert load_izahname(session, document) is None
    base = IzahnameOzeti(yapi=HalkaArzYapisi(sermaye_artirimi=adet("1"), toplam=adet("1")))
    save_izahname(session, document, base)
    save_izahname(session, document, base)  # a re-run must not duplicate rows
    session.commit()
    assert load_izahname(session, document) == base
    assert session.scalars(select(Value)).all().__len__() == 2


# --- the source rule lives in the database too --------------------------------------


def _record_id(session: Session, document: str) -> int:
    save_ftr(session, document, [FtrTahmini(kalem="A", yil=2027, deger=tl("1"))])
    session.commit()
    return session.scalars(select(Value.record_id)).one()


def _value(record_id: int, *, sayfa: int = 1, alinti: str = "q") -> Value:
    return Value(
        record_id=record_id,
        field="x",
        deger="1",
        olcek="bir",
        birim="TL",
        belge_id=DOC,
        sayfa=sayfa,
        alinti=alinti,
    )


def test_database_refuses_a_number_without_a_quote(session: Session, document: str) -> None:
    session.add(_value(_record_id(session, document), alinti=""))
    with pytest.raises(IntegrityError):
        session.commit()


def test_database_refuses_page_zero(session: Session, document: str) -> None:
    session.add(_value(_record_id(session, document), sayfa=0))
    with pytest.raises(IntegrityError):
        session.commit()


def test_database_refuses_a_value_for_a_missing_record(session: Session) -> None:
    session.add(_value(999))
    with pytest.raises(IntegrityError):  # foreign keys are switched on
        session.commit()


# --- LLM call log --------------------------------------------------------------------


def test_llm_calls_are_imported_once(session: Session, tmp_path: Path) -> None:
    from arzname.llm.log import CallRecord, append_call
    from arzname.store.models import LlmCall
    from arzname.store.repo import import_llm_calls

    log = tmp_path / "calls.jsonl"
    record = CallRecord(
        timestamp="2026-12-05T10:00:00+00:00",  # type: ignore[arg-type]
        provider="gemini",
        model="gemini-3.5-flash-lite",
        prompt_file="gerceklesme.v5.md",
        input_tokens=100,
        output_tokens=20,
        cost_usd=None,
        duration_seconds=2.5,
        document_id=DOC,
    )
    append_call(record, log)
    assert import_llm_calls(session, log) == 1
    assert import_llm_calls(session, log) == 0  # the same line is not imported twice
    session.commit()
    [row] = session.scalars(select(LlmCall)).all()
    assert (row.model, row.input_tokens, row.cost_usd, row.document_id) == (
        "gemini-3.5-flash-lite",
        100,
        None,
        DOC,
    )

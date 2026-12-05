"""Database tables (SQLAlchemy 2.x).

Five tables:
    ipo       one row per company offering
    document  one row per KAP PDF, carries the processing status (CLAUDE.md section 5)
    record    one extracted row: a forecast, a realization row, a fund plan row ...
    value     one number of a record. Every number has its source: the columns are NOT NULL
              and checked, so the "no number without a source" rule also holds in the database.
    llm_call  one row per LLM call (cost log, CLAUDE.md section 7)

Numbers are stored as text: SQLite has no exact decimal type and a float would round.
"""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Ipo(Base):
    __tablename__ = "ipo"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String, unique=True)
    company: Mapped[str] = mapped_column(String)
    broker: Mapped[str | None] = mapped_column(String)


class Document(Base):
    __tablename__ = "document"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # KAP attachment id
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipo.id"))
    kind: Mapped[str] = mapped_column(String)  # izahname | ftr | realization | fund
    notification_id: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="yeni")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    problems: Mapped[str] = mapped_column(Text, default="[]")  # JSON list of {code, message}


class Record(Base):
    __tablename__ = "record"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("document.id"))
    kind: Mapped[str] = mapped_column(String)  # ftr | realization | fund_plan | fund_income | ...
    position: Mapped[int] = mapped_column(Integer)  # order inside the document
    label: Mapped[str] = mapped_column(String)
    yil: Mapped[int | None] = mapped_column(Integer)  # FTR forecasts
    donem: Mapped[str | None] = mapped_column(String)  # realization rows
    values: Mapped[list["Value"]] = relationship(
        back_populates="record", cascade="all, delete-orphan"
    )


class Value(Base):
    __tablename__ = "value"
    __table_args__ = (
        UniqueConstraint("record_id", "field"),
        CheckConstraint("sayfa >= 1", name="page_starts_at_1"),
        CheckConstraint("length(alinti) BETWEEN 1 AND 200", name="quote_1_to_200_chars"),
        CheckConstraint("length(belge_id) >= 1", name="document_id_not_empty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    record_id: Mapped[int] = mapped_column(ForeignKey("record.id"))
    field: Mapped[str] = mapped_column(String)  # deger | tahmin | gerceklesen | oran_alt ...
    deger: Mapped[str] = mapped_column(String)  # exact decimal as text
    olcek: Mapped[str] = mapped_column(String)
    birim: Mapped[str] = mapped_column(String)
    kosul: Mapped[str | None] = mapped_column(String)
    belge_id: Mapped[str] = mapped_column(String)  # the source (Kaynak)
    sayfa: Mapped[int] = mapped_column(Integer)
    alinti: Mapped[str] = mapped_column(String)
    record: Mapped[Record] = relationship(back_populates="values")


class LlmCall(Base):
    __tablename__ = "llm_call"

    id: Mapped[int] = mapped_column(primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str] = mapped_column(String)
    model: Mapped[str] = mapped_column(String)
    prompt: Mapped[str] = mapped_column(String)  # file name with version
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    cost_usd: Mapped[str | None] = mapped_column(String)  # decimal as text; None = price unknown
    seconds: Mapped[float] = mapped_column(Float)
    document_id: Mapped[str | None] = mapped_column(String)

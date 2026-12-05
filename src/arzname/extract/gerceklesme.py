"""Turn what the LLM read from a realization table into validated `Gerceklesme` rows.

The LLM only copies text (see schemas/cikti.py). Everything that needs rules is done here
in Python, where it is tested: reading numbers, splitting "Bin EUR", adding the source.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

from arzname.llm.client import LlmProvider, complete_structured
from arzname.llm.log import ModelPrice
from arzname.llm.prompts import load_prompt
from arzname.schemas import Birim, Deger, Gerceklesme, Kaynak, Olcek
from arzname.schemas.cikti import SatirCikti, TabloCikti
from arzname.utils.numbers import parse_tr_number
from arzname.validate.checks import Problem, row_problems

_SCALES: tuple[str, ...] = get_args(Olcek)
_TABLE_UNITS: tuple[str, ...] = ("TL", "EUR", "USD")  # units a table header can carry
# Currency written in words. Only exact names: "Bin Euro" stays unknown on purpose.
_UNIT_WORDS = {"abd doları": "USD", "amerikan doları": "USD"}


def split_scale_and_unit(text: str) -> tuple[Olcek, Birim]:
    """Split a table unit line like "Bin EUR" into ("bin", "EUR"). "TL" gives ("bir", "TL")."""
    tokens = text.strip("() ").split()  # some reports print the unit as "(TL)"
    if not tokens:
        raise ValueError("Empty unit text")

    # Turkish capital dotted I ("BİN") must become a plain "i" before lower-casing.
    first = tokens[0].replace("İ", "i").lower()
    if first == "000":  # financial tables write "(000 TL)" for thousands
        first = "bin"
    if first in _SCALES:
        scale, rest = first, tokens[1:]
    else:
        scale, rest = "bir", tokens

    words = " ".join(rest).replace("İ", "i").replace("I", "ı").lower()
    if words in _UNIT_WORDS:
        return scale, _UNIT_WORDS[words]  # type: ignore[return-value]
    if len(rest) != 1 or rest[0].upper() not in _TABLE_UNITS:
        raise ValueError(f"Cannot read scale and unit from: {text!r}")
    return scale, rest[0].upper()  # type: ignore[return-value]


def _make_value(cell: str, table: TabloCikti, kaynak: Kaynak) -> Deger:
    """Build one value. A cell with a % sign is a percentage, whatever the table unit is."""
    number = parse_tr_number(cell)
    if "%" in cell:
        return Deger(deger=number, birim="%", kosul=table.kosul, kaynak=kaynak)
    scale, unit = split_scale_and_unit(table.olcek_birim_metni)
    return Deger(deger=number, olcek=scale, birim=unit, kosul=table.kosul, kaynak=kaynak)


def _make_row(row: SatirCikti, table: TabloCikti, belge_id: str, sayfa: int) -> Gerceklesme:
    kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=row.alinti)
    stated_ratio = None
    # A cell like "-2,8 puan" is a difference in points, not a realization ratio.
    if row.oran is not None and row.oran.strip() and "puan" not in row.oran.lower():
        stated_ratio = _make_value(row.oran, table, kaynak)
    yearly = None
    if row.yillik_tahmin is not None and row.yillik_tahmin.strip():
        yearly = _make_value(row.yillik_tahmin, table, kaynak)
    return Gerceklesme(
        kalem=row.kalem,
        donem=table.donem,
        tahmin=_make_value(row.tahmin, table, kaynak),
        gerceklesen=_make_value(row.gerceklesen, table, kaynak),
        belge_orani=stated_ratio,
        yillik_tahmin=yearly,
    )


def build_rows(table: TabloCikti, belge_id: str, sayfa: int) -> list[Gerceklesme]:
    """Convert the LLM's table into `Gerceklesme` rows, each value with its source."""
    # A row with an empty forecast or actual cell has nothing to compare (for example a margin
    # printed only for the actual period). It is left out; we never invent the missing cell.
    comparable = [r for r in table.satirlar if r.tahmin.strip() and r.gerceklesen.strip()]
    return [_make_row(row, table, belge_id, sayfa) for row in comparable]


@dataclass(frozen=True)
class PageExtraction:
    rows: list[Gerceklesme]
    problems: list[Problem]  # empty means every automatic check passed


def extract_page(
    *,
    provider: LlmProvider,
    model: str,
    page_text: str,
    belge_id: str,
    sayfa: int,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int = 5,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> PageExtraction:
    """Read one page: LLM copies the table, Python builds the rows, the validator checks them.

    Rows with problems are kept and the problems are reported. What to do with them
    (retry, manual review) is decided by the caller, not hidden here.
    """
    prompt = load_prompt("gerceklesme", prompt_version, prompts_dir)
    table = complete_structured(
        provider=provider,
        model=model,
        prompt=prompt,
        values={"page_text": page_text},
        schema=TabloCikti,
        log_path=log_path,
        prices=prices,
        document_id=belge_id,
        now=now,
    )
    rows = build_rows(table, belge_id=belge_id, sayfa=sayfa)
    problems = [problem for row in rows for problem in row_problems(row, {sayfa: page_text})]
    return PageExtraction(rows=rows, problems=problems)

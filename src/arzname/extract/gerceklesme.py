"""Turn what the LLM read from a realization table into validated `Gerceklesme` rows.

The LLM only copies text (see schemas/cikti.py). Everything that needs rules is done here
in Python, where it is tested: reading numbers, splitting "Bin EUR", adding the source.
"""

from typing import get_args

from arzname.schemas import Birim, Deger, Gerceklesme, Kaynak, Olcek
from arzname.schemas.cikti import SatirCikti, TabloCikti
from arzname.utils.numbers import parse_tr_number

_SCALES: tuple[str, ...] = get_args(Olcek)
_TABLE_UNITS: tuple[str, ...] = ("TL", "EUR", "USD")  # units a table header can carry


def split_scale_and_unit(text: str) -> tuple[Olcek, Birim]:
    """Split a table unit line like "Bin EUR" into ("bin", "EUR"). "TL" gives ("bir", "TL")."""
    tokens = text.split()
    if not tokens:
        raise ValueError("Empty unit text")

    # Turkish capital dotted I ("BİN") must become a plain "i" before lower-casing.
    first = tokens[0].replace("İ", "i").lower()
    if first in _SCALES:
        scale, rest = first, tokens[1:]
    else:
        scale, rest = "bir", tokens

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
    if row.oran is not None and row.oran.strip():
        stated_ratio = _make_value(row.oran, table, kaynak)
    return Gerceklesme(
        kalem=row.kalem,
        donem=table.donem,
        tahmin=_make_value(row.tahmin, table, kaynak),
        gerceklesen=_make_value(row.gerceklesen, table, kaynak),
        belge_orani=stated_ratio,
    )


def build_rows(table: TabloCikti, belge_id: str, sayfa: int) -> list[Gerceklesme]:
    """Convert the LLM's table into `Gerceklesme` rows, each value with its source."""
    return [_make_row(row, table, belge_id, sayfa) for row in table.satirlar]

"""Automatic checks on extracted values (CLAUDE.md section 8).

Every check is a pure function: it gets data and returns a list of problems. An empty
list means "no problem found". We return problems instead of raising, so one bad
extraction can report everything that is wrong with it at once.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from arzname.schemas import Deger, Gerceklesme, Kaynak
from arzname.utils.numbers import parse_tr_number

# Reports round their ratios to whole percents, so we allow a difference of 1 point.
RATIO_TOLERANCE = Decimal(1)

# A number as written in a Turkish report: 31.767, -70.254, 40,24, (1.889.100.268), 101
_CORE = r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"
# A "-" right after a digit or "%" is a range dash ("%20-25"), not a minus sign.
_NUMBER_IN_TEXT = re.compile(rf"\({_CORE}\)|(?:(?<![\d%])-)?{_CORE}", re.ASCII)


@dataclass(frozen=True)
class Problem:
    code: str  # short stable name, easy to count and to test
    message: str  # human-readable explanation


def _normalize(text: str) -> str:
    """Make all whitespace a single space; a line break after "1.000-" (digit, hyphen, then
    "TL") is joined, because the quote and the page may break the line in different places."""
    return re.sub(r"(?<=\d)- ", "-", " ".join(text.split()))


def quote_on_page(kaynak: Kaynak, page_text: str) -> list[Problem]:
    """The quote must really appear on the page it points to."""
    if _normalize(kaynak.alinti) in _normalize(page_text):
        return []
    return [
        Problem(
            "quote_not_on_page",
            f"Alıntı {kaynak.sayfa}. sayfada bulunamadı: {kaynak.alinti!r}",
        )
    ]


def number_in_quote(value: Deger) -> list[Problem]:
    """The extracted number must be written in the quote (as the document writes it)."""
    for token in _NUMBER_IN_TEXT.findall(value.kaynak.alinti):
        try:
            if parse_tr_number(token) == value.deger:
                return []
        except ValueError:
            continue  # not a valid Turkish number, keep looking
    return [
        Problem(
            "number_not_in_quote",
            f"{value.deger} sayısı alıntıda yazmıyor: {value.kaynak.alinti!r}",
        )
    ]


def ratio_matches(row: Gerceklesme) -> list[Problem]:
    """The ratio stated in the report must match actual / forecast, calculated by us."""
    if row.belge_orani is None:
        return []  # nothing to compare (margin rows have no stated ratio)
    if row.tahmin.deger == 0:
        return [
            Problem("ratio_not_computable", f"{row.kalem!r} için tahmin sıfır, oran hesaplanamaz")
        ]

    calculated = row.gerceklesen.deger / row.tahmin.deger * 100
    difference = abs(calculated - row.belge_orani.deger)
    if difference <= RATIO_TOLERANCE:
        return []
    return [
        Problem(
            "ratio_mismatch",
            f"{row.kalem!r}: belgede %{row.belge_orani.deger}, bizim hesabımız %{calculated:.1f}",
        )
    ]


def value_problems(value: Deger, pages: dict[int, str]) -> list[Problem]:
    """Source checks for one value: its page exists, the quote is there, the number is in it."""
    page_text = pages.get(value.kaynak.sayfa)
    if page_text is None:
        return [Problem("page_missing", f"{value.kaynak.sayfa}. sayfanın metni yok")]
    return quote_on_page(value.kaynak, page_text) + number_in_quote(value)


def row_problems(row: Gerceklesme, pages: dict[int, str]) -> list[Problem]:
    """Run every check on one row. `pages` maps a 1-based page number to its text."""
    problems: list[Problem] = []
    values = [row.tahmin, row.gerceklesen]
    if row.belge_orani is not None:
        values.append(row.belge_orani)
    if row.yillik_tahmin is not None:
        values.append(row.yillik_tahmin)

    for value in values:
        problems += value_problems(value, pages)

    problems += ratio_matches(row)
    return problems

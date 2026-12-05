"""Find the page of a fiyat tespit raporu that holds the yearly forecast table.

The input is OCR text, where numbers are unreliable but words and the row of years are
mostly fine. So we score a page by what the table always contains: a long row of years,
a unit line, and the labels of the cash flow rows. The score only ranks pages; it never
decides what a number is.
"""

import re
from dataclasses import dataclass

# Ten forecast years in a row ("2024 2025 ... 2033"); a chart axis has this too.
_YEAR_ROW = re.compile(r"\b20\d\d(?:\s+20\d\d){7,}\b")
MIN_YEARS_IN_ROW = 8

# (pattern, points). Patterns are searched in text lower-cased the Turkish way.
_KEYWORDS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"\b(?:bin|milyon)\s+(?:eur|tl|usd)\b"), 1),  # unit line
    (re.compile(r"serbest\s+nakit"), 2),  # "Serbest Nakit Akımları" is the table title/last row
    (re.compile(r"indirgenmi"), 1),
    (re.compile(r"net\s+işletme"), 1),
    (re.compile(r"yatırım\s+harcama"), 1),
    (re.compile(r"\bfavök\b|\bfvök\b"), 1),
)
YEAR_ROW_POINTS = 2


@dataclass(frozen=True)
class PageScore:
    page: int
    score: int


def _lower(text: str) -> str:
    """Turkish lower-case: "İ" becomes "i" and "I" becomes "ı" (Python gets both wrong)."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def score_ftr_table_page(text: str) -> int:
    lowered = _lower(text)
    score = YEAR_ROW_POINTS if _YEAR_ROW.search(lowered) else 0
    score += sum(points for pattern, points in _KEYWORDS if pattern.search(lowered))
    return score


def find_ftr_table_pages(pages: dict[int, str]) -> list[PageScore]:
    """Pages that look like the forecast table, best first. Pages with score 0 are dropped.

    Equal scores: the later page first, because the report body has the full table and the
    executive summary near the front only repeats part of it.
    """
    scored = [PageScore(page, score_ftr_table_page(text)) for page, text in pages.items()]
    ranked = sorted((s for s in scored if s.score > 0), key=lambda s: (-s.score, -s.page))
    return ranked

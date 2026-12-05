"""Scan generated text for investment-advice language (CLAUDE.md section 2 and 8).

The tool only reports what documents say. Any text we produce must be free of these words.
The list is short on purpose: every entry is a clear advice or valuation judgement.
"""

import re

from arzname.validate.checks import Problem

_FORBIDDEN = (
    "ucuz",
    "pahalı",
    "fırsat",
    "hedef fiyat",
    "öneri",  # öneririz, önerilir, öneriyoruz
    "tavsiye",
    "kaçırmayın",
    "katılın",
    "almalı",
    "satmalı",
    "alınır",
    "iyi halka arz",
    "kötü halka arz",
)


def _lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def advice_language_problems(text: str) -> list[Problem]:
    lowered = _lower(text)
    return [
        Problem("advice_language", f"Forbidden advice word: {term!r}")
        for term in _FORBIDDEN
        if re.search(re.escape(term), lowered)
    ]

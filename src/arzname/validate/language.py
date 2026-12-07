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


_QUOTED_LABEL = re.compile(r"«[^»]*»")


def advice_language_problems(text: str) -> list[Problem]:
    """Scan our own wording. A label copied from a document stands between « and » (for
    example a use-of-proceeds category such as "Yatırım Fırsatlarının Değerlendirilmesi"):
    it is the company's name for something, not our advice, so it is not scanned."""
    lowered = _lower(_QUOTED_LABEL.sub(" ", text))
    return [
        Problem("advice_language", f"Yasak tavsiye sözcüğü: {term!r}")
        for term in _FORBIDDEN
        if re.search(re.escape(term), lowered)
    ]

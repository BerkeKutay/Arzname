"""What the LLM returns for a realization table: text copied from the page, nothing more.

The LLM does not build `Deger` objects. It does not parse numbers, split units, or invent
document ids and page numbers. It only copies what it reads, and Python does the rest
(see extract/gerceklesme.py). This keeps to the rule "the LLM reads, Python calculates".
"""

from pydantic import BaseModel, Field


class SatirCikti(BaseModel):
    """One table row, as written in the document."""

    kalem: str = Field(min_length=1)  # row label, e.g. "Net Satışlar"
    tahmin: str  # forecast cell, copied exactly: "31.360", "-17.564" or "44,0%"
    gerceklesen: str  # actual cell, copied exactly
    oran: str | None  # the realization ratio cell ("101%"), or None if the row has none
    alinti: str = Field(min_length=1, max_length=200)  # the row's text from the page


class TabloCikti(BaseModel):
    olcek_birim_metni: str  # the unit line as written, e.g. "Bin EUR"
    kosul: str | None  # qualifier of the table, e.g. "TMS 29 etkisi hariç"
    donem: str  # the period of the compared columns, e.g. "01.01.2026-31.03.2026"
    satirlar: list[SatirCikti]

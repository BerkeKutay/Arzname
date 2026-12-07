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
    # The forecast for the whole year, if the table prints it next to the period columns.
    yillik_tahmin: str | None = None
    alinti: str = Field(min_length=1, max_length=200)  # the row's text from the page


class TabloCikti(BaseModel):
    olcek_birim_metni: str  # the unit line as written, e.g. "Bin EUR"
    kosul: str | None  # qualifier of the table, e.g. "TMS 29 etkisi hariç"
    donem: str  # the period of the compared columns, e.g. "01.01.2026-31.03.2026"
    satirlar: list[SatirCikti]


# --- fund usage report (Pay Tebliği md. 33) ------------------------------------------------


class DegerCikti(BaseModel):
    """One number from a sentence, with the quote that contains it."""

    metin: str  # the number as written, without currency text: "1.344.000.000"
    alinti: str = Field(min_length=1, max_length=200)


class PlanSatiriCikti(BaseModel):
    amac: str = Field(min_length=1)  # purpose, e.g. "Finansal borçluluğun azaltılması"
    oran: str  # planned share as written, a range or a single value: "%50 - 60", "%100"
    alinti: str = Field(min_length=1, max_length=200)


class GelirCikti(BaseModel):
    """The money the IPO brought in (sentences of the report, not a table)."""

    birim_metni: str  # currency as written, e.g. "TL"
    brut: DegerCikti | None  # gross cash inflow, if the page says
    tahmini_masraf: DegerCikti | None  # costs estimated in the prospectus, if the page says
    gerceklesen_masraf: DegerCikti | None  # costs that really happened, if the page says
    net: DegerCikti  # net funds after costs


class PlanSayfasiCikti(BaseModel):
    plan_satirlari: list[PlanSatiriCikti]
    gelir: GelirCikti | None  # None if the page does not state the amounts


class KullanimSatiriCikti(BaseModel):
    amac: str = Field(min_length=1)  # purpose, without the share in parentheses
    pay: str | None  # share written in the label, e.g. "%55", or None
    toplam: str  # total amount cell
    kullanilan: str  # used amount cell
    kalan: str | None  # remaining amount cell, or None if the table has no such column
    alinti: str = Field(min_length=1, max_length=200)


class KullanimSayfasiCikti(BaseModel):
    birim_metni: str  # currency of the table as written, e.g. "TL"
    satirlar: list[KullanimSatiriCikti]  # one per purpose, WITHOUT the total row
    toplam_satiri: KullanimSatiriCikti | None  # the total row, if there is one


# --- FTR forecast table, read from a page IMAGE (scanned PDF) ------------------------------


class FtrSatirCikti(BaseModel):
    kalem: str = Field(min_length=1)  # row label as written, e.g. "Net Satışlar"
    degerler: list[str]  # one cell per year, in column order, copied exactly: "81.680", "%34,4"
    alinti: str = Field(min_length=1, max_length=200)  # the row's label and cells as read


class FtrTablosuCikti(BaseModel):
    birim_metni: str  # the unit of the table as written, e.g. "Bin EUR"
    yillar: list[str]  # the year columns, e.g. ["2024", "2025", ..., "2033"]
    satirlar: list[FtrSatirCikti]


# --- prospectus (izahname) offering summary -------------------------------------------------


class OzetDegerCikti(DegerCikti):
    """Like DegerCikti, but a longer quote is accepted: the summary's sentences are long.
    Python cuts it to a window around the number (extract/izahname.py)."""

    alinti: str = Field(min_length=1, max_length=600)


class OzetSayfasiCikti(BaseModel):
    """Everything one page of the SPK summary says about the offering. Absent items are null."""

    birim_metni: str  # currency as written, e.g. "TL"
    sermaye_artirimi_adet: OzetDegerCikti | None  # shares from the capital increase
    ortak_satisi_adet: OzetDegerCikti | None  # shares sold by existing shareholders
    toplam_adet: OzetDegerCikti | None  # all shares offered
    halka_aciklik_oncesi: OzetDegerCikti | None  # "halka arz öncesi çıkarılmış sermayesine oranı"
    halka_aciklik_sonrasi: OzetDegerCikti | None  # "halka arz sonrası çıkarılmış sermayesine oranı"
    brut_gelir: OzetDegerCikti | None  # gross income of the company from the capital increase
    net_gelir: OzetDegerCikti | None  # net income of the company
    sirket_maliyeti: OzetDegerCikti | None  # total estimated cost, company column
    fiyat: OzetDegerCikti | None  # price of one share ("satış fiyatı 38,60 TL"), if stated
    plan_satirlari: list[PlanSatiriCikti]  # use of proceeds table, WITHOUT the total row

"""The offering summary of a prospectus (izahname): how many shares, sold by whom, for how much."""

from pydantic import BaseModel, Field, model_validator

from arzname.schemas.common import Deger
from arzname.schemas.fon import FonGeliri, FonKullanimPlani


class HalkaArzYapisi(BaseModel):
    """Share counts and free float, as the SPK summary of the prospectus states them."""

    sermaye_artirimi: Deger  # shares created by the capital increase (birim "adet")
    ortak_satisi: Deger | None = None  # shares sold by existing shareholders
    toplam: Deger  # all shares offered
    halka_aciklik_oncesi: Deger | None = None  # offered shares / capital before the IPO, in %
    halka_aciklik_sonrasi: Deger | None = None  # offered shares / capital after the IPO, in %
    sirket_maliyeti: Deger | None = None  # estimated offering costs borne by the company
    fiyat: Deger | None = None  # price of one share, only if the prospectus states it

    @model_validator(mode="after")
    def _units(self) -> "HalkaArzYapisi":
        counts = [self.sermaye_artirimi, self.ortak_satisi, self.toplam]
        if any(v is not None and v.birim not in ("adet", "lot") for v in counts):
            raise ValueError("Share counts must be in adet or lot")
        if self.fiyat is not None and self.fiyat.birim not in ("TL", "EUR", "USD"):
            raise ValueError("The price must be an amount of money")
        for pct in (self.halka_aciklik_oncesi, self.halka_aciklik_sonrasi):
            if pct is not None and pct.birim != "%":
                raise ValueError("Free float must be a percentage")
        return self


class IzahnameOzeti(BaseModel):
    """What the offering summary says: structure, expected income and the planned use."""

    yapi: HalkaArzYapisi
    gelir: FonGeliri | None = None  # gross and net income of the company, if stated
    plan: list[FonKullanimPlani] = Field(default_factory=list)

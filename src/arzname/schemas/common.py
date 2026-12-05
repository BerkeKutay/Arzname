"""Building blocks shared by every extracted value: where it came from, and what it is.

CLAUDE.md section 2: a number without a source never enters the dataset. That is why
`Deger.kaynak` is required, with no default.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Olcek = Literal["bir", "bin", "milyon", "milyar"]
Birim = Literal["TL", "EUR", "USD", "%", "adet", "lot", "gün"]

# Only the scale is normalized here. Currencies are never converted (it needs a rate and a date).
_SCALE_FACTOR: dict[str, Decimal] = {
    "bir": Decimal(1),
    "bin": Decimal(1_000),
    "milyon": Decimal(1_000_000),
    "milyar": Decimal(1_000_000_000),
}


class Kaynak(BaseModel):
    belge_id: str = Field(min_length=1)  # KAP attachment id (objId) of the PDF
    sayfa: int = Field(ge=1)  # PDF page index, 1-based (not the number printed on the page)
    alinti: str = Field(min_length=1, max_length=200)  # short quote that contains the value


class Deger(BaseModel):
    deger: Decimal  # the number exactly as written in the document, before applying the scale
    olcek: Olcek = "bir"
    birim: Birim
    kosul: str | None = None  # qualifier copied from the document, e.g. "TMS 29 etkisi hariç"
    kaynak: Kaynak

    @model_validator(mode="after")
    def _percent_has_no_scale(self) -> "Deger":
        if self.birim == "%" and self.olcek != "bir":
            raise ValueError("A percentage cannot have a scale")
        return self

    def base_value(self) -> Decimal:
        """The value with its scale applied (e.g. 125.438 bin EUR -> 125438000 EUR)."""
        return self.deger * _SCALE_FACTOR[self.olcek]

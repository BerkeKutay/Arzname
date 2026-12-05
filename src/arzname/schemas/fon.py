"""Fund usage: what the prospectus planned and what the fund usage report says happened."""

from pydantic import BaseModel, Field, model_validator

from arzname.schemas.common import Deger


class FonKullanimPlani(BaseModel):
    """One planned purpose. The plan is usually a range ("%50 - 60"), not one number."""

    amac: str = Field(min_length=1)
    oran_alt: Deger  # lower end of the planned share (the only value if there is no range)
    oran_ust: Deger | None = None  # upper end; None when the plan is one exact value

    @model_validator(mode="after")
    def _check_range(self) -> "FonKullanimPlani":
        if self.oran_alt.birim != "%" or (self.oran_ust and self.oran_ust.birim != "%"):
            raise ValueError("Planned shares must be percentages")
        if self.oran_ust is not None and self.oran_alt.deger > self.oran_ust.deger:
            raise ValueError("Lower end of the range is above the upper end")
        return self


class FonGeliri(BaseModel):
    """The money the IPO brought in, in the report's words."""

    # Only the net amount is always stated; some reports give no gross or no costs.
    brut: Deger | None = None  # gross cash inflow
    tahmini_masraf: Deger | None = None  # costs estimated in the prospectus
    gerceklesen_masraf: Deger | None = None  # costs that really happened
    net: Deger  # net funds after costs

    @model_validator(mode="after")
    def _same_unit(self) -> "FonGeliri":
        values = [
            v for v in (self.brut, self.tahmini_masraf, self.gerceklesen_masraf) if v is not None
        ] + [self.net]
        if len({(v.birim, v.olcek) for v in values}) != 1:
            raise ValueError("All amounts of the income must have the same unit and scale")
        return self


class FonKullanimDurumu(BaseModel):
    """One row of the "FON KULLANIM YERLERİ DAĞILIMI" table."""

    amac: str = Field(min_length=1)
    pay: Deger | None = None  # share written in the row label, e.g. %55
    # The planned amount is either one amount (`toplam`) or a min-max range
    # (`toplam_alt` and `toplam_ust`), depending on how the report prints it.
    toplam: Deger | None = None
    toplam_alt: Deger | None = None
    toplam_ust: Deger | None = None
    kullanilan: Deger
    kalan: Deger | None = None  # some reports have no "remaining" column

    @model_validator(mode="after")
    def _check_units(self) -> "FonKullanimDurumu":
        if self.toplam is None:
            if self.toplam_alt is None or self.toplam_ust is None:
                raise ValueError("A planned amount (one amount or a full range) is required")
            if self.toplam_alt.base_value() > self.toplam_ust.base_value():
                raise ValueError("Lower end of the planned amount is above the upper end")
        elif self.toplam_alt is not None or self.toplam_ust is not None:
            raise ValueError("Give either one planned amount or a range, not both")
        amounts = [
            v
            for v in (self.toplam, self.toplam_alt, self.toplam_ust, self.kullanilan, self.kalan)
            if v is not None
        ]
        if len({(v.birim, v.olcek) for v in amounts}) != 1:
            raise ValueError("Total, used and remaining must have the same unit and scale")
        if self.pay is not None and self.pay.birim != "%":
            raise ValueError("The share must be a percentage")
        return self

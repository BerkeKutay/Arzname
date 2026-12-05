"""One row of a "forecast vs actual" table from an assumption realization report."""

from pydantic import BaseModel, Field, model_validator

from arzname.schemas.common import Deger


class Gerceklesme(BaseModel):
    kalem: str = Field(min_length=1)  # row label as written, e.g. "Net Satışlar"
    donem: str = Field(min_length=1)  # period as written, e.g. "01.01.2026-31.03.2026"
    tahmin: Deger  # forecast (T)
    gerceklesen: Deger  # actual (G)
    # The ratio the report states. Some rows (margins) have none. Our own ratio is
    # calculated in Python later; the validator compares the two (CLAUDE.md section 6).
    belge_orani: Deger | None = None

    @model_validator(mode="after")
    def _check_units(self) -> "Gerceklesme":
        # A forecast and an actual in different units cannot be compared.
        if self.tahmin.birim != self.gerceklesen.birim:
            raise ValueError("Forecast and actual must have the same unit")
        if self.tahmin.olcek != self.gerceklesen.olcek:
            raise ValueError("Forecast and actual must have the same scale")
        if self.belge_orani is not None and self.belge_orani.birim != "%":
            raise ValueError("The stated ratio must be a percentage")
        return self

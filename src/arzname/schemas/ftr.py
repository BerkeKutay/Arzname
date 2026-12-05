"""A forecast from the price determination report (FTR): one item, one year."""

from pydantic import BaseModel, Field

from arzname.schemas.common import Deger


class FtrTahmini(BaseModel):
    kalem: str = Field(min_length=1)  # item as written, e.g. "FAVÖK"
    yil: int = Field(ge=1990, le=2100)
    deger: Deger

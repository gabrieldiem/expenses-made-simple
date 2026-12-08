"""Exchange rates."""

from decimal import Decimal

from pydantic import BaseModel, Field

from models.common import Month, RateText


class RateResponse(BaseModel):
    """Units of `currency` per US dollar in `month`."""

    month: Month
    currency: str
    per_usd: RateText


class PutRateRequest(BaseModel):
    """A month's rate."""

    per_usd: Decimal = Field(gt=0, max_digits=18, decimal_places=6)

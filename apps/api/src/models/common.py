"""Shared field types for the API contract."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import PlainSerializer, StringConstraints

from services.money import format_month

Month = Annotated[date, PlainSerializer(format_month, return_type=str)]
MonthText = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}$")]
CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
RateText = Annotated[
    Decimal, PlainSerializer(lambda value: format(value.normalize(), "f"), return_type=str)
]
Language = Literal["en", "es"]
Trust = Literal["you", "ai", "review"]

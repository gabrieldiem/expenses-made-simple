"""exchange_rates: how many units of a currency one US dollar bought, per person and month."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class ExchangeRate(Base):  # pylint: disable=too-few-public-methods
    """`per_usd` units of `currency` per US dollar, for the month starting `month`."""

    __tablename__ = "exchange_rates"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[date] = mapped_column(Date, primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    per_usd: Mapped[Decimal] = mapped_column(Numeric(18, 6))

"""transactions: one purchase each, in the currency it was charged in."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Transaction(Base):  # pylint: disable=too-few-public-methods
    """A purchase. The amount is in minor units (cents) of `currency` and is never converted
    when stored: totals convert at read time, with that month's rate."""

    __tablename__ = "transactions"
    __table_args__ = (Index("ix_transactions_user_day", "user_id", "occurred_on"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("merchants.id", ondelete="CASCADE"), index=True
    )
    occurred_on: Mapped[date] = mapped_column(Date)
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    payment_method_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("payment_methods.id", ondelete="SET NULL")
    )
    # Overrides the merchant's category for this one purchase. Null: follow the merchant.
    category: Mapped[str | None] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(String(200), default="", server_default="")
    # manual, import or demo.
    source: Mapped[str] = mapped_column(String(8))
    # The statement line it came from, when it was imported. Null: typed in by hand.
    descriptor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("merchant_descriptors.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

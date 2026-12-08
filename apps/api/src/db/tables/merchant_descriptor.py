"""merchant_descriptors: each way a bank printed a merchant, like `FARMACITY 215`."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class MerchantDescriptor(Base):  # pylint: disable=too-few-public-methods
    """One descriptor of one merchant. Merchant memory matches statements against these."""

    __tablename__ = "merchant_descriptors"
    __table_args__ = (UniqueConstraint("user_id", "descriptor_key"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("merchants.id", ondelete="CASCADE"), index=True
    )
    # As printed, and normalized for matching (services/descriptor.py).
    descriptor: Mapped[str] = mapped_column(String(160))
    descriptor_key: Mapped[str] = mapped_column(String(160))
    # This descriptor's own category when it differs from its merchant's: PEDIDOSYA*MARKET is
    # groceries while the rest of PedidosYa is dining. Null follows the merchant.
    category: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

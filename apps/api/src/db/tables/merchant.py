"""merchants: merchant memory. What each statement descriptor means, for one person."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Merchant(Base):  # pylint: disable=too-few-public-methods
    """A place money went. Imported ones carry the descriptor the bank printed; ones added by hand
    have none. `status`: confirmed (by the person), guessed (by the AI) or unknown (the AI
    couldn't tell)."""

    __tablename__ = "merchants"
    __table_args__ = (UniqueConstraint("user_id", "descriptor_key"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # As printed, and normalized for matching (services/descriptor.py). Null: added by hand.
    descriptor: Mapped[str | None] = mapped_column(String(160))
    descriptor_key: Mapped[str | None] = mapped_column(String(160))
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(10))
    # 0 to 100. 100 once confirmed.
    confidence: Mapped[int] = mapped_column(SmallInteger)
    # The AI's one-sentence reason for its guess, in the person's language.
    reason: Mapped[str] = mapped_column(String(400), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

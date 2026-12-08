"""merchants: one place money went, however many descriptors the bank used for it."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Merchant(Base):  # pylint: disable=too-few-public-methods
    """A merchant as the person knows it: Farmacity, whichever branch or terminal charged.
    `status`: confirmed (by the person), guessed (by the AI) or unknown (the AI couldn't tell).
    Its descriptors are in merchant_descriptors."""

    __tablename__ = "merchants"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(10))
    # 0 to 100. 100 once confirmed.
    confidence: Mapped[int] = mapped_column(SmallInteger)
    # The AI's one-sentence reason for its guess, in the person's language.
    reason: Mapped[str] = mapped_column(String(400), default="", server_default="")
    # How the person dresses it up: one emoji, or a small logo (PNG, resized on upload).
    emoji: Mapped[str | None] = mapped_column(String(16))
    logo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    # Changes with each logo, so browsers never show an old one. Null: no logo.
    logo_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

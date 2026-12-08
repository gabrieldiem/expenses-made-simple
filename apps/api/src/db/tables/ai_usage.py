"""ai_usage: what each AI call cost, in tokens and US dollars. Never what was sent or answered."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class AiUsage(Base):  # pylint: disable=too-few-public-methods
    """One call. `job`: reading (a statement) or merchants (guessing descriptors).
    `key_source`: yours or server, whose account paid."""

    __tablename__ = "ai_usage"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    model: Mapped[str] = mapped_column(String(60))
    job: Mapped[str] = mapped_column(String(10))
    key_source: Mapped[str] = mapped_column(String(8))
    # Which key paid: SecretBox.fingerprint and its last four characters. Null before 2026-12.
    key_id: Mapped[str | None] = mapped_column(String(16), index=True)
    key_hint: Mapped[str | None] = mapped_column(String(4))
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    # At the price of the day it ran (resources/ai_providers.json).
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(14, 8))

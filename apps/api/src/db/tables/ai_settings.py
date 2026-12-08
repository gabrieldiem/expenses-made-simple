"""ai_settings: a person's AI provider, model, threshold and (encrypted) API key."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class AiSettings(Base):  # pylint: disable=too-few-public-methods
    """One row per person who changed anything; everyone else gets the settings.json defaults."""

    __tablename__ = "ai_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    provider: Mapped[str] = mapped_column(String(20))
    ask_below: Mapped[int] = mapped_column(SmallInteger)
    # The model they picked; null, or one the server's provider doesn't offer, means its default.
    model: Mapped[str | None] = mapped_column(String(80))
    # Fernet token (services/secret_box.py). Never returned; only the last four characters are.
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    api_key_hint: Mapped[str | None] = mapped_column(String(8))
    # The person says the Anthropic organization behind their key has Zero Data Retention.
    zdr_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

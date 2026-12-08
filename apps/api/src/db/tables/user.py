"""users: one account per person. Email is stored lower-cased."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class User(Base):  # pylint: disable=too-few-public-methods
    """An expense-simple account, and the profile the AI prompts are built from."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    display_name: Mapped[str] = mapped_column(String(40))
    language: Mapped[str] = mapped_column(String(2))
    # Totals and charts open in this currency.
    main_currency: Mapped[str] = mapped_column(String(3))
    # Where they live, the language their statements are in, the cards and banks they use and
    # a few words on how they spend: all of it goes into the AI prompts, so guesses fit.
    city: Mapped[str] = mapped_column(String(80), default="", server_default="")
    statement_language: Mapped[str] = mapped_column(String(40), default="", server_default="")
    banks: Mapped[str] = mapped_column(String(120), default="", server_default="")
    about: Mapped[str] = mapped_column(Text, default="", server_default="")
    # How numbers look: es-AR (1.234,56) or en-US (1,234.56), whatever the language.
    number_format: Mapped[str] = mapped_column(String(5), default="es-AR", server_default="es-AR")
    # Which exchange rate their numbers follow (official, mep, card, own). Informational.
    rate_kind: Mapped[str] = mapped_column(
        String(12), default="official", server_default="official"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

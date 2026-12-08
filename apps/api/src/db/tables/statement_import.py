"""statement_imports: one uploaded statement on its way to becoming purchases."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class StatementImport(Base):  # pylint: disable=too-few-public-methods
    """`status`: reading → matching → ready → added, or discarded, or failed (with
    `error_code`). The file is kept only until it's read."""

    __tablename__ = "statement_imports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(200))
    media_type: Mapped[str] = mapped_column(String(60))
    size_bytes: Mapped[int] = mapped_column(Integer)
    file: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    status: Mapped[str] = mapped_column(String(10))
    error_code: Mapped[str | None] = mapped_column(String(40))
    # What the vision model returned, as it returned it.
    markdown: Mapped[str] = mapped_column(Text, default="", server_default="")
    # The matched rows (models/imports.py ImportRow), until they're added.
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    added_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reading_model: Mapped[str] = mapped_column(String(60), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

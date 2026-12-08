"""categories: the categories a person made for themselves, next to the built-in ones."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run
# (not when linted alone). Typing is checked by mypy.
# pylint: disable=unsubscriptable-object

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class OwnCategory(Base):  # pylint: disable=too-few-public-methods
    """ "Cloud", made by one person. Purchases, merchants and descriptors refer to it by `key`
    (c- and eight hex digits), the way they refer to a built-in one by its id."""

    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(24))
    name: Mapped[str] = mapped_column(String(40))
    # The categorical chart slot, 1 to 8, shared with the built-in category that has it.
    color: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

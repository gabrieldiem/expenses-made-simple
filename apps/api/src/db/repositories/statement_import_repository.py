"""SQL for statement imports."""

import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from db.tables.statement_import import StatementImport


class StatementImportRepository:
    """Reads and writes `statement_imports`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, item: StatementImport) -> StatementImport:
        """Insert and flush."""
        self._session.add(item)
        await self._session.flush()
        return item

    async def get(self, user_id: uuid.UUID, import_id: uuid.UUID) -> StatementImport | None:
        """One of theirs, without the file."""
        item = await self._session.get(StatementImport, import_id)
        return item if item is not None and item.user_id == user_id else None

    async def get_with_file(self, import_id: uuid.UUID) -> StatementImport | None:
        """Any import, with the uploaded file loaded (for the background reader)."""
        result = await self._session.execute(
            select(StatementImport)
            .where(StatementImport.id == import_id)
            .options(undefer(StatementImport.file))
        )
        return result.scalar_one_or_none()

    async def recent(self, user_id: uuid.UUID, limit: int) -> list[StatementImport]:
        """Their latest imports, newest first."""
        result = await self._session.execute(
            select(StatementImport)
            .where(StatementImport.user_id == user_id)
            .order_by(StatementImport.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars())

    async def save(self, item: StatementImport) -> StatementImport:
        """Flush changes."""
        await self._session.flush()
        return item

    async def delete(self, item: StatementImport) -> None:
        """Remove it; purchases it added stay."""
        await self._session.delete(item)
        await self._session.flush()

    async def delete_unfinished_before(self, moment: datetime) -> int:
        """Delete imports never added or discarded that are older than `moment`."""
        result = await self._session.execute(
            delete(StatementImport)
            .where(
                StatementImport.created_at < moment,
                StatementImport.status.in_(("reading", "matching", "ready", "failed")),
            )
            .returning(StatementImport.id)
        )
        return len(result.all())

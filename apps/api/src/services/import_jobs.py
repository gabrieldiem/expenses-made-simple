"""Run the reader after the upload has answered, in a database session of its own."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from logging import Logger

from sqlalchemy.ext.asyncio import AsyncSession

from services.import_reader import ImportReader
from services.pending_imports import PendingImport
from services.statement_files import StatementFile

SessionScope = Callable[[], AbstractAsyncContextManager[AsyncSession]]
ReaderFactory = Callable[[AsyncSession], ImportReader]


class ImportJobs:
    """Background work for imports. The request's session is closed by the time this runs."""

    def __init__(self, sessions: SessionScope, build_reader: ReaderFactory, logger: Logger) -> None:
        self._sessions = sessions
        self._build_reader = build_reader
        self._logger = logger

    async def read(self, item: PendingImport, upload: StatementFile, note: str = "") -> None:
        """Read one import and commit what it cost. The upload goes out of scope when this
        returns, which is the only place it ever was."""
        try:
            async with self._sessions() as session:
                await self._build_reader(session).process(item, upload, note)
                await session.commit()
        except Exception as error:  # pylint: disable=broad-exception-caught
            # Nobody to raise to. Log the type only: a message could quote the statement.
            self._logger.error("Reading import %s crashed: %s", item.id, type(error).__name__)
            item.status, item.error_code = "failed", "unexpected"
            item.forget_content()

    async def recategorize(self, item: PendingImport, note: str) -> None:
        """Guess an import's merchants and categories again, in the background: on a whole
        statement it takes longer than a request should wait. Whatever happens, the rows stay."""
        try:
            async with self._sessions() as session:
                await self._build_reader(session).recategorize(item, note)
                await session.commit()
        except Exception as error:  # pylint: disable=broad-exception-caught
            self._logger.error(
                "Guessing import %s again crashed: %s", item.id, type(error).__name__
            )
            item.status, item.notice = "ready", "unexpected"

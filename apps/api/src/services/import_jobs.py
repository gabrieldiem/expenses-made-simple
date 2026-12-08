"""Run the reader after the upload has answered, in a session of its own."""

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from logging import Logger

from sqlalchemy.ext.asyncio import AsyncSession

from services.import_reader import ImportReader

SessionScope = Callable[[], AbstractAsyncContextManager[AsyncSession]]
ReaderFactory = Callable[[AsyncSession], ImportReader]


class ImportJobs:
    """Background work for imports. The request's session is closed by the time this runs."""

    def __init__(self, sessions: SessionScope, build_reader: ReaderFactory, logger: Logger) -> None:
        self._sessions = sessions
        self._build_reader = build_reader
        self._logger = logger

    async def read(self, import_id: uuid.UUID) -> None:
        """Read one import and commit what happened, even a failure."""
        try:
            async with self._sessions() as session:
                await self._build_reader(session).process(import_id)
                await session.commit()
        except Exception:  # pylint: disable=broad-exception-caught
            # A background task has nobody to raise to: log it, and the import stays in
            # `reading` until it's discarded or cleaned up.
            self._logger.exception("Reading import %s crashed", import_id)

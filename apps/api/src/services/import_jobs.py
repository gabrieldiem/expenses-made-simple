"""Run the reader after the upload has answered, in a database session of its own."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from logging import Logger

from sqlalchemy.ext.asyncio import AsyncSession

from services.import_assistant import ImportAssistant
from services.import_reader import ImportReader
from services.pending_imports import PendingImport
from services.statement_files import StatementFile

SessionScope = Callable[[], AbstractAsyncContextManager[AsyncSession]]
ReaderFactory = Callable[[AsyncSession], ImportReader]
AssistantFactory = Callable[[AsyncSession], ImportAssistant]


class ImportJobs:
    """Background work for imports. The request's session is closed by the time this runs."""

    def __init__(
        self,
        sessions: SessionScope,
        builders: tuple[ReaderFactory, AssistantFactory],
        logger: Logger,
    ) -> None:
        self._sessions = sessions
        self._build_reader, self._build_assistant = builders
        self._logger = logger

    async def read(self, item: PendingImport, upload: StatementFile, note: str = "") -> None:
        """Read one import and commit what it cost. The upload goes out of scope when this
        returns, which is the only place it ever was."""
        try:
            async with self._sessions() as session:
                await self._build_reader(session).process(item, upload, note)
                # The assistant takes a first look as soon as the lines are there.
                item.assistant.busy = item.status == "ready"
                await session.commit()
        except Exception as error:  # pylint: disable=broad-exception-caught
            # Nobody to raise to. Log the type only: a message could quote the statement.
            self._logger.error("Reading import %s crashed: %s", item.id, type(error).__name__)
            item.status, item.error_code = "failed", "unexpected"
            item.forget_content()
            return
        if item.assistant.busy:
            await self.assist(item, first_look=True)

    async def assist(self, item: PendingImport, first_look: bool = False) -> None:
        """The assistant's next answer on an import, in the background: it can take longer than
        a request should wait. Whatever happens, the import's lines stay as they are."""
        try:
            async with self._sessions() as session:
                await self._build_assistant(session).respond(item, first_look)
                await session.commit()
        except Exception as error:  # pylint: disable=broad-exception-caught
            self._logger.error(
                "The assistant on import %s crashed: %s", item.id, type(error).__name__
            )
            item.assistant.busy, item.assistant.notice = False, "unexpected"

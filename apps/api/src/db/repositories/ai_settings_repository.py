"""SQL for AI settings."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.ai_settings import AiSettings


class AiSettingsRepository:
    """Reads and writes `ai_settings`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: uuid.UUID) -> AiSettings | None:
        """Their row, if they changed anything."""
        return await self._session.get(AiSettings, user_id)

    async def save(self, settings: AiSettings) -> AiSettings:
        """Insert or flush changes."""
        self._session.add(settings)
        await self._session.flush()
        return settings

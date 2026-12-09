"""SQL for AI usage."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.ai_usage import AiUsage
from db.tables.user import User


class AiUsageRepository:
    """Reads and writes `ai_usage`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, usage: AiUsage) -> AiUsage:
        """Record one call."""
        self._session.add(usage)
        await self._session.flush()
        return usage

    async def since(self, user_id: uuid.UUID, moment: datetime | None) -> list[AiUsage]:
        """Their calls since `moment` (all of them when None), oldest first."""
        query = select(AiUsage).where(AiUsage.user_id == user_id)
        if moment is not None:
            query = query.where(AiUsage.created_at >= moment)
        result = await self._session.execute(query.order_by(AiUsage.created_at))
        return list(result.scalars())

    async def everyone(self) -> list[tuple[AiUsage, str]]:
        """Every call on the server with the email of whoever made it, oldest first. For the
        backoffice only."""
        result = await self._session.execute(
            select(AiUsage, User.email)
            .join(User, User.id == AiUsage.user_id)
            .order_by(AiUsage.created_at)
        )
        return [(row[0], row[1]) for row in result.all()]

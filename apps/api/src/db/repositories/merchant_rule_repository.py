"""SQL for the rules people teach the AI."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.merchant_rule import MerchantRule


class MerchantRuleRepository:
    """Reads and writes `merchant_rules`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for(self, user_id: uuid.UUID) -> list[MerchantRule]:
        """Their rules, in the order they wrote them."""
        result = await self._session.execute(
            select(MerchantRule)
            .where(MerchantRule.user_id == user_id)
            .order_by(MerchantRule.created_at, MerchantRule.id)
        )
        return list(result.scalars())

    async def get(self, user_id: uuid.UUID, rule_id: uuid.UUID) -> MerchantRule | None:
        """One of theirs, or None."""
        rule = await self._session.get(MerchantRule, rule_id)
        return rule if rule is not None and rule.user_id == user_id else None

    async def add(self, rule: MerchantRule) -> MerchantRule:
        """Insert and flush."""
        self._session.add(rule)
        await self._session.flush()
        return rule

    async def delete(self, rule: MerchantRule) -> None:
        """Remove it."""
        await self._session.delete(rule)
        await self._session.flush()

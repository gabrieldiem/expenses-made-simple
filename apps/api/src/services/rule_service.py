"""Rules a person teaches the AI, in their own words."""

import uuid

from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.tables.merchant_rule import MerchantRule
from db.tables.user import User
from services.errors import RuleNotFound, TooManyRules

MAX_RULES = 50


class RuleService:
    """Owns `merchant_rules`."""

    def __init__(self, repository: MerchantRuleRepository) -> None:
        self._repository = repository

    async def list(self, user: User) -> list[MerchantRule]:
        """Theirs, in writing order."""
        return await self._repository.list_for(user.id)

    async def add(self, user: User, text: str) -> MerchantRule:
        """A new rule, up to MAX_RULES."""
        if len(await self._repository.list_for(user.id)) >= MAX_RULES:
            raise TooManyRules(str(user.id))
        return await self._repository.add(MerchantRule(user_id=user.id, text=text.strip()))

    async def remove(self, user: User, rule_id: uuid.UUID) -> None:
        """Delete one."""
        rule = await self._repository.get(user.id, rule_id)
        if rule is None:
            raise RuleNotFound(str(rule_id))
        await self._repository.delete(rule)

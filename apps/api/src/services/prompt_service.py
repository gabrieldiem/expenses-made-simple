"""The prompts for one person: their profile, rules and confirmed merchants filled in."""

from collections import Counter

from db.repositories.merchant_repository import MerchantRepository
from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.user import User
from services.prompts import KnownMerchant, ProfileFacts, Segment, merchant_prompt, reading_prompt
from services.spending import CONFIRMED


class PromptService:
    """Builds the reading and merchant prompts from what the database knows about someone."""

    def __init__(
        self,
        merchants: MerchantRepository,
        transactions: TransactionRepository,
        rules: MerchantRuleRepository,
        currencies: tuple[str, ...],
        known_limit: int,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._merchants = merchants
        self._transactions = transactions
        self._rules = rules
        self._currencies = currencies
        self._known_limit = known_limit

    def facts(self, user: User) -> ProfileFacts:
        """What the prompts say about them."""
        return ProfileFacts(
            name=user.display_name,
            city=user.city,
            statement_language=user.statement_language,
            banks=user.banks,
            about=user.about,
            language=user.language,
            main_currency=user.main_currency,
            other_currencies=tuple(c for c in self._currencies if c != user.main_currency),
        )

    def reading(self, user: User) -> list[Segment]:
        """The vision prompt."""
        return reading_prompt(self.facts(user))

    async def merchant(self, user: User, ask_below: int) -> list[Segment]:
        """The merchant prompt, with their rules and their most used confirmed merchants."""
        rules = [rule.text for rule in await self._rules.list_for(user.id)]
        counts = Counter(await self._transactions.count_by_merchant(user.id))
        confirmed = [
            m
            for m in await self._merchants.list_for(user.id)
            if m.status == CONFIRMED and m.descriptor
        ]
        confirmed.sort(key=lambda m: (-counts[m.id], m.name))
        known = [
            KnownMerchant(m.descriptor or "", m.name, m.category)
            for m in confirmed[: self._known_limit]
        ]
        return merchant_prompt(self.facts(user), rules, known, ask_below)

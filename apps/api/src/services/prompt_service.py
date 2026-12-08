"""The prompts for one person: their profile, rules and confirmed merchants filled in."""

from collections import Counter

from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.user import User
from services.category_service import CategoryService
from services.prompts import (
    AssistantFacts,
    CategoryOption,
    KnownMerchant,
    PaymentOption,
    ProfileFacts,
    Segment,
    merchant_prompt,
    reading_prompt,
    note_segments,
)
from services.spending import CONFIRMED


class PromptService:
    """Builds the reading and merchant prompts from what the database knows about someone."""

    def __init__(
        self,
        repositories: tuple[MerchantRepository, MerchantDescriptorRepository],
        transactions: TransactionRepository,
        rules: MerchantRuleRepository,
        currencies: tuple[str, ...],
        known_limit: int,
        others: tuple[CategoryService, PaymentMethodRepository],
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._categories, self._methods = others
        self._merchants, self._descriptors = repositories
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

    def reading(self, user: User, note: str = "") -> list[Segment]:
        """The reading prompt, with the person's note about a previous reading if any."""
        return reading_prompt(self.facts(user)) + note_segments(note)

    async def merchant(self, user: User, ask_below: int, note: str = "") -> list[Segment]:
        """The merchant prompt, with their rules and the descriptors of their most used
        confirmed merchants (every store and terminal of one merchant, so variants match)."""
        rules = [rule.text for rule in await self._rules.list_for(user.id)]
        known = await self._known(user)
        options = await self.category_options(user)
        prompt = merchant_prompt(self.facts(user), rules, known, ask_below, options)
        return prompt + note_segments(note)

    async def assistant(self, user: User, ask_below: int) -> AssistantFacts:
        """Everything the import assistant is told about them."""
        return AssistantFacts(
            profile=self.facts(user),
            rules=[rule.text for rule in await self._rules.list_for(user.id)],
            known=await self._known(user),
            categories=await self.category_options(user),
            methods=[
                PaymentOption(str(m.id), m.name, m.kind)
                for m in await self._methods.list_for(user.id)
            ],
            ask_below=ask_below,
        )

    async def _known(self, user: User) -> list[KnownMerchant]:
        """The descriptors of their most used confirmed merchants, up to the limit."""
        counts = Counter(await self._transactions.count_by_merchant(user.id))
        confirmed = {
            m.id: m for m in await self._merchants.list_for(user.id) if m.status == CONFIRMED
        }
        descriptors = [
            d for d in await self._descriptors.list_for(user.id) if d.merchant_id in confirmed
        ]
        descriptors.sort(
            key=lambda d: (-counts[d.merchant_id], confirmed[d.merchant_id].name, d.descriptor)
        )
        return [
            KnownMerchant(
                d.descriptor,
                confirmed[d.merchant_id].name,
                d.category or confirmed[d.merchant_id].category,
            )
            for d in descriptors[: self._known_limit]
        ]

    async def category_options(self, user: User) -> list[CategoryOption]:
        """The categories the model may pick: the built-in ones and theirs, with their names."""
        return [CategoryOption(c.id, c.name) for c in await self._categories.list(user)]

"""Merchant memory: what each descriptor means, and the queue of guesses waiting for the person."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.user import User
from services.catalog import check_category
from services.conversion import converted
from services.errors import MerchantNotFound
from services.spending import CONFIRMED, needs_review, trust_of


@dataclass(frozen=True, slots=True)
class MerchantEntry:
    """A merchant with how often and how much it was paid, in the person's main currency."""

    merchant: Merchant
    purchases: int
    total: int
    trust: str
    needs_review: bool


class MerchantService:
    """Owns `merchants`."""

    def __init__(
        self,
        merchants: MerchantRepository,
        transactions: TransactionRepository,
        rates: ExchangeRateRepository,
        now: Callable[[], datetime],
    ) -> None:
        self._merchants = merchants
        self._transactions = transactions
        self._rates = rates
        self._now = now

    async def memory(self, user: User, ask_below: int) -> list[MerchantEntry]:
        """Every merchant with purchases, biggest first."""
        rates = await self._rates.table_for(user.id)
        stats: dict[uuid.UUID, list[int]] = {}
        for transaction, merchant in await self._transactions.all_for(user.id):
            entry = stats.setdefault(merchant.id, [0, 0])
            entry[0] += 1
            entry[1] += converted(transaction, user.main_currency, rates) or 0
        merchants = await self._merchants.get_many(user.id, set(stats))
        entries = [
            MerchantEntry(
                merchant=m,
                purchases=stats[m.id][0],
                total=stats[m.id][1],
                trust=trust_of(m, ask_below),
                needs_review=needs_review(m, ask_below),
            )
            for m in merchants.values()
        ]
        return sorted(entries, key=lambda e: (-e.total, e.merchant.name))

    async def review_queue(self, user: User, ask_below: int) -> list[MerchantEntry]:
        """Guesses that wait for the person, least sure first."""
        waiting = [e for e in await self.memory(user, ask_below) if e.needs_review]
        return sorted(waiting, key=lambda e: (e.merchant.confidence, -e.total))

    async def confirm(
        self, user: User, merchant_id: uuid.UUID, name: str, category: str
    ) -> Merchant:
        """Remember what this merchant is. Every purchase from it follows, past and future."""
        merchant = await self._merchants.get(user.id, merchant_id)
        if merchant is None:
            raise MerchantNotFound(str(merchant_id))
        merchant.name = name.strip()
        merchant.category = check_category(category)
        merchant.status = CONFIRMED
        merchant.confidence = 100
        merchant.confirmed_at = self._now()
        return await self._merchants.save(merchant)

"""Merchant memory: merchants, their descriptors, how they look, and the queue of guesses
waiting for the person."""

import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.user import User
from services.catalog import UNSORTED
from services.category_service import CategoryService
from services.conversion import converted
from services.errors import CannotMergeIntoItself, InvalidEmoji, MerchantNotFound
from services.images import logo_png
from services.spending import CONFIRMED, needs_review, trust_of


@dataclass(frozen=True, slots=True)
class MerchantEntry:
    """A merchant, its descriptors, and how often and how much it was paid (main currency)."""

    merchant: Merchant
    purchases: int
    total: int
    trust: str
    needs_review: bool
    descriptors: list[MerchantDescriptor] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class MerchantChanges:
    """Fields to change; None leaves one as it is. `clear_emoji` removes it."""

    name: str | None = None
    category: str | None = None
    emoji: str | None = None
    clear_emoji: bool = False


def check_emoji(text: str) -> str:
    """One visible symbol (an emoji with its modifiers or flag pairs), not letters or digits."""
    cleaned = text.strip()
    visible = [ch for ch in cleaned if unicodedata.category(ch) not in ("Mn", "Cf", "Sk")]
    if not cleaned or len(cleaned) > 16 or not 1 <= len(visible) <= 2:
        raise InvalidEmoji(cleaned)
    if any(unicodedata.category(ch).startswith(("L", "N")) for ch in visible):
        raise InvalidEmoji(cleaned)
    return cleaned


class MerchantService:
    """Owns `merchants` and `merchant_descriptors`."""

    def __init__(
        self,
        repositories: tuple[
            MerchantRepository,
            MerchantDescriptorRepository,
            TransactionRepository,
            ExchangeRateRepository,
        ],
        categories: CategoryService,
        now: Callable[[], datetime],
    ) -> None:
        self._merchants, self._descriptors, self._transactions, self._rates = repositories
        self._categories = categories
        self._now = now

    async def memory(self, user: User, ask_below: int) -> list[MerchantEntry]:
        """Every merchant with purchases or descriptors, biggest first."""
        rates = await self._rates.table_for(user.id)
        stats: dict[uuid.UUID, list[int]] = {}
        for transaction, merchant in await self._transactions.all_for(user.id):
            entry = stats.setdefault(merchant.id, [0, 0])
            entry[0] += 1
            entry[1] += converted(transaction, user.main_currency, rates) or 0
        by_merchant: dict[uuid.UUID, list[MerchantDescriptor]] = {}
        for descriptor in await self._descriptors.list_for(user.id):
            by_merchant.setdefault(descriptor.merchant_id, []).append(descriptor)
        merchants = await self._merchants.get_many(user.id, set(stats) | set(by_merchant))
        entries = [
            MerchantEntry(
                merchant=m,
                purchases=stats.get(m.id, [0, 0])[0],
                total=stats.get(m.id, [0, 0])[1],
                trust=trust_of(m, ask_below),
                needs_review=needs_review(m, ask_below),
                descriptors=by_merchant.get(m.id, []),
            )
            for m in merchants.values()
        ]
        return sorted(entries, key=lambda e: (-e.total, e.merchant.name))

    async def _get(self, user: User, merchant_id: uuid.UUID) -> Merchant:
        merchant = await self._merchants.get(user.id, merchant_id)
        if merchant is None:
            raise MerchantNotFound(str(merchant_id))
        return merchant

    async def confirm(
        self, user: User, merchant_id: uuid.UUID, name: str, category: str
    ) -> Merchant:
        """Remember what this merchant is. Every purchase from it follows, past and future."""
        changes = MerchantChanges(name=name, category=category)
        return await self.change(user, merchant_id, changes)

    async def change(
        self, user: User, merchant_id: uuid.UUID, changes: MerchantChanges
    ) -> Merchant:
        """Rename, recategorize or restyle a merchant. A new name or category confirms it, once
        it has a real category (an unknown one stays unknown until it gets one)."""
        merchant = await self._get(user, merchant_id)
        if changes.name is not None:
            merchant.name = changes.name.strip()
        if changes.category is not None:
            merchant.category = await self._categories.check(user, changes.category)
        touched = changes.name is not None or changes.category is not None
        if touched and merchant.category != UNSORTED:
            merchant.status, merchant.confidence, merchant.confirmed_at = (
                CONFIRMED,
                100,
                self._now(),
            )
        if changes.clear_emoji:
            merchant.emoji = None
        elif changes.emoji is not None:
            merchant.emoji = check_emoji(changes.emoji)
        return await self._merchants.save(merchant)

    async def set_logo(self, user: User, merchant_id: uuid.UUID, data: bytes) -> Merchant:
        """Store a logo, squared and shrunk."""
        merchant = await self._get(user, merchant_id)
        merchant.logo = logo_png(data)
        merchant.logo_version = (merchant.logo_version or 0) + 1
        return await self._merchants.save(merchant)

    async def remove_logo(self, user: User, merchant_id: uuid.UUID) -> Merchant:
        """Back to the emoji or initial."""
        merchant = await self._get(user, merchant_id)
        merchant.logo, merchant.logo_version = None, None
        return await self._merchants.save(merchant)

    async def logo(self, user: User, merchant_id: uuid.UUID) -> bytes:
        """The logo's PNG, or MerchantNotFound when there's none."""
        merchant = await self._merchants.get_with_logo(user.id, merchant_id)
        if merchant is None or not merchant.logo:
            raise MerchantNotFound(str(merchant_id))
        return merchant.logo

    async def merge(self, user: User, source_id: uuid.UUID, target_id: uuid.UUID) -> Merchant:
        """One merchant becomes part of another: its descriptors and purchases move, it goes."""
        source = await self._get(user, source_id)
        target = await self._get(user, target_id)
        if source.id == target.id:
            raise CannotMergeIntoItself(str(source_id))
        await self._descriptors.move(user.id, source.id, target.id)
        await self._transactions.move(user.id, source.id, target.id)
        if not target.emoji and source.emoji:
            target.emoji = source.emoji
        await self._merchants.delete(source)
        return await self._merchants.save(target)

"""Changes to an import's lines before they're added: made by the person, or by the assistant
with their approval. Both go through here, so they never disagree.

The lines stay in memory until the import is added. What a change teaches is stored at once:
a descriptor that now names a merchant (with every past purchase read from it following), a new
category, a new card, a rule.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.payment_method import PaymentMethod
from db.tables.user import User
from services.catalog import UNSORTED
from services.category_service import CategoryService, CategoryView
from services.descriptor import descriptor_key
from services.errors import ImportRowNotFound, UnknownCategory
from services.import_types import ImportRow
from services.payment_method_service import KINDS, PaymentMethodService
from services.pending_imports import PendingImport
from services.rule_service import RuleService
from services.spending import CONFIRMED, UNKNOWN

NOTE_MAX = 200


@dataclass(frozen=True, slots=True)
class EditorParts:
    """What editing an import touches."""

    merchants: MerchantRepository
    descriptors: MerchantDescriptorRepository
    transactions: TransactionRepository
    payment_methods: PaymentMethodService
    categories: CategoryService
    rules: RuleService


class ImportEditor:
    """Edits a ready import's lines, and stores what each edit teaches."""

    def __init__(self, parts: EditorParts, now: Callable[[], datetime]) -> None:
        self._parts = parts
        self._now = now

    @staticmethod
    def _check_rows(item: PendingImport, indexes: list[int]) -> set[int]:
        known = {r.index for r in item.rows}
        missing = [i for i in indexes if i not in known]
        if missing or not indexes:
            raise ImportRowNotFound(str(missing))
        return set(indexes)

    async def set_category(
        self, user: User, item: PendingImport, indexes: list[int], category: str
    ) -> None:
        """File these lines under a category: a built-in one or one of theirs."""
        wanted = self._check_rows(item, indexes)
        if category not in await self._parts.categories.ids(user):
            raise UnknownCategory(category)
        item.rows = [
            replace(r, category=category) if r.index in wanted and _editable(r) else r
            for r in item.rows
        ]

    async def set_merchant(
        self, user: User, item: PendingImport, indexes: list[int], name: str
    ) -> Merchant:
        """Say which merchant these lines are: one they have, by name, or a new one. Merchant
        memory learns it now: each line's descriptor names that merchant from here on, past
        purchases read from it follow, and so do other lines of this import with it."""
        wanted = self._check_rows(item, indexes)
        rows = [r for r in item.rows if r.index in wanted and _editable(r)]
        category = next((r.category for r in rows if r.category != UNSORTED), UNSORTED)
        merchant = await self._merchant_named(user, name.strip()[:80], category)
        linked: dict[str, MerchantDescriptor] = {}
        for row in rows:
            key = descriptor_key(row.descriptor)
            if key not in linked:
                linked[key] = await self._link(user, key, row.descriptor, merchant)
        item.rows = [_named(r, merchant, linked) for r in item.rows]
        return merchant

    def set_included(self, item: PendingImport, indexes: list[int], included: bool) -> None:
        """Put lines in, or leave them out, when the import is added."""
        wanted = self._check_rows(item, indexes)
        item.rows = [
            replace(r, included=included) if r.index in wanted and _editable(r) else r
            for r in item.rows
        ]

    def set_note(self, item: PendingImport, indexes: list[int], note: str) -> None:
        """A note kept with each of these purchases."""
        wanted = self._check_rows(item, indexes)
        text = note.strip()[:NOTE_MAX]
        item.rows = [replace(r, note=text) if r.index in wanted else r for r in item.rows]

    async def set_payment_method(
        self, user: User, item: PendingImport, method_id: uuid.UUID | None
    ) -> None:
        """What paid for the purchases in this import; None for nothing."""
        checked = await self._parts.payment_methods.check(user, method_id)
        item.payment_method_id = str(checked) if checked else None

    async def make_payment_method(self, user: User, name: str, kind: str) -> PaymentMethod:
        """One of theirs with this name, made if they don't have it."""
        for method in await self._parts.payment_methods.list(user):
            if method.name.lower() == name.strip().lower():
                return method
        kind = kind if kind in KINDS else "card"
        return await self._parts.payment_methods.add(user, name.strip()[:40], kind)

    async def own_category(self, user: User, name: str) -> str | None:
        """The id of their own category with this name, ignoring case."""
        for category in await self._parts.categories.list(user):
            if category.own and (category.name or "").lower() == name.strip().lower():
                return category.id
        return None

    async def make_category(self, user: User, name: str, color: int | None) -> CategoryView:
        """One of their categories with this name, made if they don't have it."""
        for category in await self._parts.categories.list(user):
            if category.own and (category.name or "").lower() == name.strip().lower():
                return category
        return await self._parts.categories.add(user, name.strip()[:40], color)

    async def add_rule(self, user: User, text: str) -> None:
        """A sentence the merchant model reads from now on; once, however often it's asked."""
        sentence = text.strip()[:300]
        known = {r.text.strip().lower() for r in await self._parts.rules.list(user)}
        if sentence.lower() not in known:
            await self._parts.rules.add(user, sentence)

    async def _merchant_named(self, user: User, name: str, category: str) -> Merchant:
        """Their merchant with this name, confirmed now that they named it; or a new one."""
        known = UNSORTED if category == UNSORTED else category
        found = await self._parts.merchants.find_by_name(user.id, name)
        if found is None:
            return await self._parts.merchants.add(
                Merchant(
                    user_id=user.id,
                    name=name,
                    category=known,
                    status=UNKNOWN if known == UNSORTED else CONFIRMED,
                    confidence=0 if known == UNSORTED else 100,
                    reason="",
                    confirmed_at=None if known == UNSORTED else self._now(),
                )
            )
        if found.status != CONFIRMED and known != UNSORTED:
            if found.category == UNSORTED or found.status == UNKNOWN:
                found.category = known
            found.status, found.confidence, found.confirmed_at = CONFIRMED, 100, self._now()
            await self._parts.merchants.save(found)
        return found

    async def _link(
        self, user: User, key: str, text: str, merchant: Merchant
    ) -> MerchantDescriptor:
        """Point the descriptor at the merchant, making it if it's new. Past purchases read from
        it move along; a merchant left with nothing is removed."""
        descriptors, transactions = self._parts.descriptors, self._parts.transactions
        existing = await descriptors.find(user.id, key)
        if existing is None:
            return await descriptors.add(
                MerchantDescriptor(
                    user_id=user.id, merchant_id=merchant.id, descriptor=text, descriptor_key=key
                )
            )
        if existing.merchant_id != merchant.id:
            previous = existing.merchant_id
            existing.merchant_id = merchant.id
            await descriptors.save(existing)
            await transactions.follow_descriptor(user.id, existing.id, merchant.id)
            await self._drop_if_empty(user, previous)
        return existing

    async def _drop_if_empty(self, user: User, merchant_id: uuid.UUID) -> None:
        if await self._parts.descriptors.count_for(user.id, merchant_id):
            return
        if (await self._parts.transactions.count_by_merchant(user.id)).get(merchant_id):
            return
        merchant = await self._parts.merchants.get(user.id, merchant_id)
        if merchant is not None:
            await self._parts.merchants.delete(merchant)


def _editable(row: ImportRow) -> bool:
    """Purchases already recorded stay as they are: they won't be added again."""
    return row.match != "duplicate"


def _named(row: ImportRow, merchant: Merchant, linked: dict[str, MerchantDescriptor]) -> ImportRow:
    descriptor = linked.get(descriptor_key(row.descriptor))
    if descriptor is None or not _editable(row):
        return row
    return replace(
        row,
        merchant_id=str(merchant.id),
        descriptor_id=str(descriptor.id),
        name=merchant.name,
        match="edited",
        confidence=100,
        reason="",
    )

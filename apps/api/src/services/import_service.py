"""Statement imports: start one, look at what was read, add it to spending or discard it.
Imports live in memory (pending_imports.py); adding writes the purchases, and nothing else."""

import hashlib
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.transaction import Transaction
from db.tables.user import User
from services.catalog import UNSORTED
from services.category_service import CategoryService
from services.descriptor import descriptor_key
from services.assistant_types import Turn
from services.errors import (
    AssistantBusy,
    FileTooLarge,
    ImportNotFound,
    ImportNotReady,
    UnknownCategory,
)
from services.import_reader import UNKNOWN_BELOW
from services.import_types import ImportRow
from services.merchant_matcher import name_key
from services.payment_method_service import PaymentMethodService
from services.pending_imports import PendingImport, PendingImports, SeenBefore
from services.repeat_finder import RepeatFinder
from services.spending import GUESSED, UNKNOWN
from services.statement_files import StatementFile, kind_of


@dataclass(frozen=True, slots=True)
class AddChoices:
    """Which rows to leave out, what paid for the rest, and the categories the person picked
    for rows, by index."""

    skip: frozenset[int] = frozenset()
    payment_method_id: uuid.UUID | None = None
    categories: dict[int, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AddResult:
    """How many purchases an import added, and how many of its lines were on record already."""

    added: int
    already: int


@dataclass(slots=True)
class _Learned:
    """Merchants and descriptors created while adding one import."""

    by_key: dict[str, MerchantDescriptor]
    by_name: dict[str, Merchant]


class ImportService:
    """Starts imports, and turns a ready one into purchases."""

    def __init__(
        self,
        store: PendingImports,
        repositories: tuple[
            MerchantRepository,
            MerchantDescriptorRepository,
            TransactionRepository,
        ],
        services: tuple[PaymentMethodService, CategoryService],
        limits: tuple[int, Callable[[], datetime]],
    ) -> None:
        self._store = store
        self._merchants, self._descriptors, self._transactions = repositories
        self._payment_methods, self._categories = services
        self._max_bytes, self._now = limits

    def start(self, user: User, upload: StatementFile) -> PendingImport:
        """Check the file and open a pending import, being read. The caller schedules reading."""
        if not upload.data:
            raise FileTooLarge("empty")
        if len(upload.data) > self._max_bytes:
            raise FileTooLarge(str(len(upload.data)))
        kind_of(upload)
        name = (upload.file_name.strip() or "statement")[:200]
        sha256 = hashlib.sha256(upload.data).hexdigest()
        waiting = [i for i in self._store.list(user.id) if i.file_sha256 == sha256]
        item = self._store.start(user.id, name, upload.media_type, len(upload.data))
        item.file_sha256 = sha256
        if any(i.status not in ("added", "failed") for i in waiting):
            item.seen = SeenBefore("pending", file_name=waiting[0].file_name)
        return item

    def get(self, user: User, import_id: uuid.UUID) -> PendingImport:
        """One of theirs."""
        item = self._store.get(user.id, import_id)
        if item is None:
            raise ImportNotFound(str(import_id))
        return item

    def editable(self, user: User, import_id: uuid.UUID) -> PendingImport:
        """One of theirs that's ready: its lines can still change."""
        item = self.get(user, import_id)
        if item.status != "ready":
            raise ImportNotReady(item.status)
        return item

    def ask_assistant(self, user: User, import_id: uuid.UUID, message: str) -> PendingImport:
        """Add the person's message (none: a fresh look) and mark the assistant as answering.
        The caller schedules the answer. AssistantBusy while it's still on the last one."""
        item = self.editable(user, import_id)
        if item.assistant.busy:
            raise AssistantBusy(str(import_id))
        if message.strip():
            item.assistant.turns.append(Turn("person", message.strip()))
        item.assistant.busy, item.assistant.notice = True, None
        return item

    def recent(self, user: User) -> list[PendingImport]:
        """Theirs that this server still remembers."""
        return self._store.list(user.id)

    def discard(self, user: User, import_id: uuid.UUID) -> None:
        """Forget an import now. Purchases it already added stay."""
        if not self._store.discard(user.id, import_id):
            raise ImportNotFound(str(import_id))

    async def add(self, user: User, import_id: uuid.UUID, choices: AddChoices) -> AddResult:
        """Turn a ready import into purchases, learning new descriptors. Lines that are on
        record by now (another import of the same statement was added meanwhile) are left out
        and counted."""
        item = self.get(user, import_id)
        if item.status != "ready":
            raise ImportNotReady(item.status)
        chosen = choices.payment_method_id or _id_or_none(item.payment_method_id)
        method_id = await self._payment_methods.check(user, chosen)
        ids = await self._categories.ids(user)
        picked = {index: _checked(c, ids) for index, c in choices.categories.items()}
        wanted = [r for r in item.rows if _wanted(r, choices)]
        already = await RepeatFinder(self._transactions).repeated(user.id, wanted)
        existing = {d.descriptor_key: d for d in await self._descriptors.list_for(user.id)}
        learned = _Learned(by_key=existing, by_name={})
        fresh = [r for r in wanted if r.index not in already]
        for row in fresh:
            category = picked.get(row.index, row.category)
            await self._add_row(user, replace(row, category=category), learned, method_id)
        item.status, item.added_count, item.finished_at = "added", len(fresh), self._now()
        item.forget_content()
        return AddResult(added=len(fresh), already=len(already))

    async def _add_row(
        self, user: User, row: ImportRow, learned: _Learned, method_id: uuid.UUID | None
    ) -> None:
        descriptor, merchant = await self._descriptor_for(user, row, learned)
        await self._learn_category(descriptor, merchant, row.category)
        await self._transactions.add(
            Transaction(
                user_id=user.id,
                merchant_id=descriptor.merchant_id,
                descriptor_id=descriptor.id,
                occurred_on=date.fromisoformat(row.occurred_on),
                amount_minor=row.amount_minor,
                currency=row.currency,
                payment_method_id=method_id,
                category=_own_category(row.category, merchant),
                note=row.note,
                source="import",
            )
        )

    async def _learn_category(
        self, descriptor: MerchantDescriptor, merchant: Merchant, category: str
    ) -> None:
        """Remember a line's category on its descriptor when it isn't its merchant's, so the
        next statement files it the same way."""
        own = _own_category(category, merchant)
        if own != descriptor.category and category != UNSORTED:
            descriptor.category = own
            await self._descriptors.save(descriptor)

    async def _descriptor_for(
        self, user: User, row: ImportRow, learned: _Learned
    ) -> tuple[MerchantDescriptor, Merchant]:
        """The descriptor this row came from, and its merchant: known, or new on a known or new
        merchant."""
        key = descriptor_key(row.descriptor)
        if key in learned.by_key:
            known = learned.by_key[key]
            merchant = await self._merchants.get(user.id, known.merchant_id)
            assert merchant is not None  # the foreign key cascades
            return known, merchant
        merchant = await self._merchant_for(user, row, learned)
        descriptor = await self._descriptors.add(
            MerchantDescriptor(
                user_id=user.id,
                merchant_id=merchant.id,
                descriptor=row.descriptor,
                descriptor_key=key,
            )
        )
        learned.by_key[key] = descriptor
        return descriptor, merchant

    async def _merchant_for(self, user: User, row: ImportRow, learned: _Learned) -> Merchant:
        if row.merchant_id is not None:
            merchant = await self._merchants.get(user.id, uuid.UUID(row.merchant_id))
            if merchant is not None:
                return merchant
        unknown = row.match == "unknown" or row.confidence < UNKNOWN_BELOW
        name = name_key(row.name)
        # Two descriptors guessed as the same merchant in one statement are one merchant.
        if not unknown and name in learned.by_name:
            return learned.by_name[name]
        merchant = await self._merchants.add(
            Merchant(
                user_id=user.id,
                name=row.name,
                category=row.category,
                status=UNKNOWN if unknown else GUESSED,
                confidence=row.confidence,
                reason=row.reason,
            )
        )
        if not unknown:
            learned.by_name[name] = merchant
        return merchant


def _wanted(row: ImportRow, choices: AddChoices) -> bool:
    return row.index not in choices.skip and row.included and row.match != "duplicate"


def _id_or_none(value: str | None) -> uuid.UUID | None:
    return uuid.UUID(value) if value else None


def _checked(category: str, ids: tuple[str, ...]) -> str:
    if category not in ids:
        raise UnknownCategory(category)
    return category


def _own_category(category: str, merchant: Merchant) -> str | None:
    """A line's category when it differs from what its merchant would give; None follows the
    merchant."""
    merchant_category = UNSORTED if merchant.status == UNKNOWN else merchant.category
    return None if category in (merchant_category, UNSORTED) else category

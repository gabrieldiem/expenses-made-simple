"""Statement imports: upload, look at what was read, add it to spending or discard it."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from db.repositories.merchant_repository import MerchantRepository
from db.repositories.statement_import_repository import StatementImportRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.statement_import import StatementImport
from db.tables.transaction import Transaction
from db.tables.user import User
from services.descriptor import descriptor_key
from services.errors import FileNotSupported, FileTooLarge, ImportNotFound, ImportNotReady
from services.import_reader import UNKNOWN_BELOW
from services.import_types import ImportRow
from services.payment_method_service import PaymentMethodService
from services.spending import GUESSED, UNKNOWN

MEDIA_TYPES = ("application/pdf", "image/jpeg", "image/png", "image/webp", "image/gif")
_RECENT = 10


@dataclass(frozen=True, slots=True)
class Upload:
    """A file as it arrived."""

    file_name: str
    media_type: str
    data: bytes


@dataclass(frozen=True, slots=True)
class AddChoices:
    """Which rows to leave out, and what paid for the rest."""

    skip: frozenset[int] = frozenset()
    payment_method_id: uuid.UUID | None = None


class ImportService:
    """Owns `statement_imports` and turns a ready one into purchases."""

    def __init__(
        self,
        repositories: tuple[StatementImportRepository, MerchantRepository, TransactionRepository],
        payment_methods: PaymentMethodService,
        now: Callable[[], datetime],
        limits: tuple[int, int],
    ) -> None:
        self._imports, self._merchants, self._transactions = repositories
        self._payment_methods = payment_methods
        self._now = now
        self._max_bytes, self._keep_days = limits

    async def start(self, user: User, upload: Upload) -> StatementImport:
        """Store the upload, waiting to be read. Old unfinished imports are cleaned up here."""
        media_type = upload.media_type.split(";")[0].strip().lower()
        if media_type not in MEDIA_TYPES:
            raise FileNotSupported(media_type)
        if not upload.data:
            raise FileNotSupported("empty")
        if len(upload.data) > self._max_bytes:
            raise FileTooLarge(str(len(upload.data)))
        await self._imports.delete_unfinished_before(self._now() - timedelta(days=self._keep_days))
        return await self._imports.add(
            StatementImport(
                user_id=user.id,
                file_name=(upload.file_name.strip() or "statement")[:200],
                media_type=media_type,
                size_bytes=len(upload.data),
                file=upload.data,
                status="reading",
                markdown="",
                rows=[],
            )
        )

    async def get(self, user: User, import_id: uuid.UUID) -> StatementImport:
        """One of theirs."""
        item = await self._imports.get(user.id, import_id)
        if item is None:
            raise ImportNotFound(str(import_id))
        return item

    async def recent(self, user: User) -> list[StatementImport]:
        """Their latest imports."""
        return await self._imports.recent(user.id, _RECENT)

    async def discard(self, user: User, import_id: uuid.UUID) -> None:
        """Forget an import. Purchases it already added stay."""
        await self._imports.delete(await self.get(user, import_id))

    async def add(self, user: User, import_id: uuid.UUID, choices: AddChoices) -> int:
        """Turn a ready import into purchases, creating merchants it guessed. Returns how many."""
        item = await self.get(user, import_id)
        if item.status != "ready":
            raise ImportNotReady(item.status)
        method_id = await self._payment_methods.check(user, choices.payment_method_id)
        created: dict[str, Merchant] = {}
        added = 0
        for row in (ImportRow.from_json(r) for r in item.rows):
            if row.index in choices.skip or row.match == "duplicate":
                continue
            merchant = await self._merchant_for(user, row, created)
            await self._transactions.add(
                Transaction(
                    user_id=user.id,
                    merchant_id=merchant.id,
                    occurred_on=date.fromisoformat(row.occurred_on),
                    amount_minor=row.amount_minor,
                    currency=row.currency,
                    payment_method_id=method_id,
                    category=None,
                    note="",
                    source="import",
                    import_id=item.id,
                )
            )
            added += 1
        item.status, item.added_count, item.finished_at = "added", added, self._now()
        await self._imports.save(item)
        return added

    async def _merchant_for(
        self, user: User, row: ImportRow, created: dict[str, Merchant]
    ) -> Merchant:
        if row.merchant_id is not None:
            merchant = await self._merchants.get(user.id, uuid.UUID(row.merchant_id))
            if merchant is not None:
                return merchant
        key = descriptor_key(row.descriptor)
        if key not in created:
            unknown = row.match == "unknown" or row.confidence < UNKNOWN_BELOW
            created[key] = await self._merchants.add(
                Merchant(
                    user_id=user.id,
                    descriptor=row.descriptor,
                    descriptor_key=key,
                    name=row.name,
                    category=row.category,
                    status=UNKNOWN if unknown else GUESSED,
                    confidence=row.confidence,
                    reason=row.reason,
                )
            )
        return created[key]

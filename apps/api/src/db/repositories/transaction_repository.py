"""SQL for purchases."""

import uuid
from datetime import date

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.transaction import Transaction


class TransactionRepository:
    """Reads and writes `transactions`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def between(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[Transaction, Merchant]]:
        """Their purchases from start to end inclusive, with each one's merchant, newest first."""
        return [(t, m) for t, m, _ in await self.between_with_descriptors(user_id, start, end)]

    async def between_with_descriptors(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[Transaction, Merchant, MerchantDescriptor | None]]:
        """Like between(), with the descriptor each imported purchase came from."""
        result = await self._session.execute(
            select(Transaction, Merchant, MerchantDescriptor)
            .join(Merchant, Merchant.id == Transaction.merchant_id)
            .outerjoin(MerchantDescriptor, MerchantDescriptor.id == Transaction.descriptor_id)
            .where(
                Transaction.user_id == user_id,
                Transaction.occurred_on >= start,
                Transaction.occurred_on <= end,
            )
            .order_by(Transaction.occurred_on.desc(), Transaction.created_at.desc())
        )
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def all_for(self, user_id: uuid.UUID) -> list[tuple[Transaction, Merchant]]:
        """Every purchase they have, oldest first (export)."""
        result = await self._session.execute(
            select(Transaction, Merchant)
            .join(Merchant, Merchant.id == Transaction.merchant_id)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.occurred_on, Transaction.created_at)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def first_day(self, user_id: uuid.UUID) -> date | None:
        """The day of their oldest purchase."""
        result = await self._session.execute(
            select(func.min(Transaction.occurred_on)).where(Transaction.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
        """One of theirs, or None."""
        found = await self._session.get(Transaction, transaction_id)
        return found if found is not None and found.user_id == user_id else None

    async def add(self, transaction: Transaction) -> Transaction:
        """Insert and flush."""
        self._session.add(transaction)
        await self._session.flush()
        return transaction

    async def save(self, transaction: Transaction) -> Transaction:
        """Flush changes."""
        await self._session.flush()
        return transaction

    async def many(
        self, user_id: uuid.UUID, ids: list[uuid.UUID]
    ) -> list[tuple[Transaction, Merchant]]:
        """Theirs among these ids, each with its merchant. Someone else's are left out."""
        result = await self._session.execute(
            select(Transaction, Merchant)
            .join(Merchant, Merchant.id == Transaction.merchant_id)
            .where(Transaction.user_id == user_id, Transaction.id.in_(ids))
        )
        return [(row[0], row[1]) for row in result.all()]

    async def flush(self) -> None:
        """Write pending changes to loaded purchases."""
        await self._session.flush()

    async def delete_many(self, user_id: uuid.UUID, ids: list[uuid.UUID]) -> int:
        """Remove theirs among these ids; how many went."""
        result = await self._session.execute(
            delete(Transaction).where(Transaction.user_id == user_id, Transaction.id.in_(ids))
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def delete(self, transaction: Transaction) -> None:
        """Remove it."""
        await self._session.delete(transaction)
        await self._session.flush()

    async def move(self, user_id: uuid.UUID, source: uuid.UUID, target: uuid.UUID) -> None:
        """Give every purchase of one merchant to another."""
        await self._session.execute(
            update(Transaction)
            .where(Transaction.user_id == user_id, Transaction.merchant_id == source)
            .values(merchant_id=target)
        )

    async def follow_descriptor(
        self, user_id: uuid.UUID, descriptor_id: uuid.UUID, merchant_id: uuid.UUID
    ) -> None:
        """Give every purchase read from one descriptor to the merchant it now names."""
        await self._session.execute(
            update(Transaction)
            .where(Transaction.user_id == user_id, Transaction.descriptor_id == descriptor_id)
            .values(merchant_id=merchant_id)
        )

    async def count_by_merchant(self, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
        """How many purchases each merchant has."""
        result = await self._session.execute(
            select(Transaction.merchant_id, func.count())
            .where(Transaction.user_id == user_id)
            .group_by(Transaction.merchant_id)
        )
        return {row[0]: int(row[1]) for row in result.all()}

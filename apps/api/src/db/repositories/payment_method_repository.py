"""SQL for payment methods."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.payment_method import PaymentMethod


class PaymentMethodRepository:
    """Reads and writes `payment_methods`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for(self, user_id: uuid.UUID) -> list[PaymentMethod]:
        """A person's cards and accounts, oldest first."""
        result = await self._session.execute(
            select(PaymentMethod)
            .where(PaymentMethod.user_id == user_id)
            .order_by(PaymentMethod.created_at, PaymentMethod.name)
        )
        return list(result.scalars())

    async def get(self, user_id: uuid.UUID, method_id: uuid.UUID) -> PaymentMethod | None:
        """One of theirs, or None."""
        method = await self._session.get(PaymentMethod, method_id)
        return method if method is not None and method.user_id == user_id else None

    async def get_by_name(self, user_id: uuid.UUID, name: str) -> PaymentMethod | None:
        """Theirs with this name, ignoring case."""
        result = await self._session.execute(
            select(PaymentMethod).where(
                PaymentMethod.user_id == user_id, func.lower(PaymentMethod.name) == name.lower()
            )
        )
        return result.scalar_one_or_none()

    async def add(self, method: PaymentMethod) -> PaymentMethod:
        """Insert and flush."""
        self._session.add(method)
        await self._session.flush()
        return method

    async def save(self, method: PaymentMethod) -> PaymentMethod:
        """Flush changes."""
        await self._session.flush()
        return method

    async def delete(self, method: PaymentMethod) -> None:
        """Remove it; its purchases keep existing without a payment method."""
        await self._session.delete(method)
        await self._session.flush()

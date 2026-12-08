"""SQL for the categories people make."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.category import OwnCategory
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.transaction import Transaction


class CategoryRepository:
    """Reads and writes `categories`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for(self, user_id: uuid.UUID) -> list[OwnCategory]:
        """A person's own categories, oldest first."""
        result = await self._session.execute(
            select(OwnCategory)
            .where(OwnCategory.user_id == user_id)
            .order_by(OwnCategory.created_at, OwnCategory.name)
        )
        return list(result.scalars())

    async def get(self, user_id: uuid.UUID, key: str) -> OwnCategory | None:
        """One of theirs by key, or None."""
        result = await self._session.execute(
            select(OwnCategory).where(OwnCategory.user_id == user_id, OwnCategory.key == key)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, user_id: uuid.UUID, name: str) -> OwnCategory | None:
        """One of theirs with this name, ignoring case."""
        result = await self._session.execute(
            select(OwnCategory).where(
                OwnCategory.user_id == user_id, func.lower(OwnCategory.name) == name.lower()
            )
        )
        return result.scalar_one_or_none()

    async def add(self, category: OwnCategory) -> OwnCategory:
        """Insert and flush."""
        self._session.add(category)
        await self._session.flush()
        return category

    async def save(self, category: OwnCategory) -> OwnCategory:
        """Flush changes."""
        await self._session.flush()
        return category

    async def delete(self, category: OwnCategory, fallback: str) -> None:
        """Remove it. Merchants in it move to `fallback`; purchases and descriptors that had it
        as their own category follow their merchant again."""
        user, key = category.user_id, category.key
        await self._session.execute(
            update(Merchant)
            .where(Merchant.user_id == user, Merchant.category == key)
            .values(category=fallback)
        )
        await self._session.execute(
            update(MerchantDescriptor)
            .where(MerchantDescriptor.user_id == user, MerchantDescriptor.category == key)
            .values(category=None)
        )
        await self._session.execute(
            update(Transaction)
            .where(Transaction.user_id == user, Transaction.category == key)
            .values(category=None)
        )
        await self._session.delete(category)
        await self._session.flush()

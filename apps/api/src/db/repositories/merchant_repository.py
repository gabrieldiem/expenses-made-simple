"""SQL for merchants."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from db.tables.merchant import Merchant


class MerchantRepository:
    """Reads and writes `merchants`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for(self, user_id: uuid.UUID) -> list[Merchant]:
        """Every merchant a person has (without logos)."""
        result = await self._session.execute(
            select(Merchant).where(Merchant.user_id == user_id).order_by(Merchant.name)
        )
        return list(result.scalars())

    async def get(self, user_id: uuid.UUID, merchant_id: uuid.UUID) -> Merchant | None:
        """One of theirs, or None."""
        merchant = await self._session.get(Merchant, merchant_id)
        return merchant if merchant is not None and merchant.user_id == user_id else None

    async def get_with_logo(self, user_id: uuid.UUID, merchant_id: uuid.UUID) -> Merchant | None:
        """One of theirs, with the logo's bytes loaded."""
        result = await self._session.execute(
            select(Merchant)
            .where(Merchant.id == merchant_id, Merchant.user_id == user_id)
            .options(undefer(Merchant.logo))
        )
        return result.scalar_one_or_none()

    async def get_many(self, user_id: uuid.UUID, ids: set[uuid.UUID]) -> dict[uuid.UUID, Merchant]:
        """Theirs, by id."""
        if not ids:
            return {}
        result = await self._session.execute(
            select(Merchant).where(Merchant.user_id == user_id, Merchant.id.in_(ids))
        )
        return {m.id: m for m in result.scalars()}

    async def find_by_name(self, user_id: uuid.UUID, name: str) -> Merchant | None:
        """A merchant with this name, ignoring case: confirmed ones first, then the oldest."""
        result = await self._session.execute(
            select(Merchant)
            .where(Merchant.user_id == user_id, func.lower(Merchant.name) == name.lower())
            .order_by((Merchant.status != "confirmed"), Merchant.created_at)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def add(self, merchant: Merchant) -> Merchant:
        """Insert and flush."""
        self._session.add(merchant)
        await self._session.flush()
        return merchant

    async def save(self, merchant: Merchant) -> Merchant:
        """Flush changes."""
        await self._session.flush()
        return merchant

    async def delete(self, merchant: Merchant) -> None:
        """Remove it (after its descriptors and purchases moved elsewhere)."""
        await self._session.delete(merchant)
        await self._session.flush()

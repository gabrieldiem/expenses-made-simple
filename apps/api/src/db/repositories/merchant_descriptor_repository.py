"""SQL for merchant descriptors."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.merchant_descriptor import MerchantDescriptor


class MerchantDescriptorRepository:
    """Reads and writes `merchant_descriptors`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for(self, user_id: uuid.UUID) -> list[MerchantDescriptor]:
        """Every descriptor a person's merchants have, oldest first."""
        result = await self._session.execute(
            select(MerchantDescriptor)
            .where(MerchantDescriptor.user_id == user_id)
            .order_by(MerchantDescriptor.created_at, MerchantDescriptor.descriptor)
        )
        return list(result.scalars())

    async def get(self, user_id: uuid.UUID, descriptor_id: uuid.UUID) -> MerchantDescriptor | None:
        """One of theirs, or None."""
        found = await self._session.get(MerchantDescriptor, descriptor_id)
        return found if found is not None and found.user_id == user_id else None

    async def find(self, user_id: uuid.UUID, key: str) -> MerchantDescriptor | None:
        """Theirs with this normalized descriptor (services/descriptor.py), or None."""
        result = await self._session.execute(
            select(MerchantDescriptor).where(
                MerchantDescriptor.user_id == user_id, MerchantDescriptor.descriptor_key == key
            )
        )
        return result.scalar_one_or_none()

    async def count_for(self, user_id: uuid.UUID, merchant_id: uuid.UUID) -> int:
        """How many descriptors one merchant has."""
        result = await self._session.execute(
            select(func.count()).where(
                MerchantDescriptor.user_id == user_id, MerchantDescriptor.merchant_id == merchant_id
            )
        )
        return int(result.scalar_one())

    async def add(self, descriptor: MerchantDescriptor) -> MerchantDescriptor:
        """Insert and flush."""
        self._session.add(descriptor)
        await self._session.flush()
        return descriptor

    async def save(self, descriptor: MerchantDescriptor) -> MerchantDescriptor:
        """Flush changes."""
        await self._session.flush()
        return descriptor

    async def move(self, user_id: uuid.UUID, source: uuid.UUID, target: uuid.UUID) -> None:
        """Give every descriptor of one merchant to another."""
        await self._session.execute(
            update(MerchantDescriptor)
            .where(MerchantDescriptor.user_id == user_id, MerchantDescriptor.merchant_id == source)
            .values(merchant_id=target)
        )

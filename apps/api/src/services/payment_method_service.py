"""The cards, accounts and cash a person pays with."""

import uuid

from db.repositories.payment_method_repository import PaymentMethodRepository
from db.tables.payment_method import PaymentMethod
from db.tables.user import User
from services.errors import PaymentMethodNameTaken, PaymentMethodNotFound

KINDS = ("card", "account", "cash")


class PaymentMethodService:
    """Owns `payment_methods`."""

    def __init__(self, repository: PaymentMethodRepository) -> None:
        self._repository = repository

    async def list(self, user: User) -> list[PaymentMethod]:
        """Theirs, oldest first."""
        return await self._repository.list_for(user.id)

    async def add(self, user: User, name: str, kind: str) -> PaymentMethod:
        """A new one. Names are unique per person, ignoring case."""
        if await self._repository.get_by_name(user.id, name) is not None:
            raise PaymentMethodNameTaken(name)
        return await self._repository.add(PaymentMethod(user_id=user.id, name=name, kind=kind))

    async def change(
        self, user: User, method_id: uuid.UUID, name: str | None, kind: str | None
    ) -> PaymentMethod:
        """Change the name, the kind, or both. Purchases follow: they point at the method."""
        method = await self._get(user, method_id)
        if name is not None:
            other = await self._repository.get_by_name(user.id, name)
            if other is not None and other.id != method.id:
                raise PaymentMethodNameTaken(name)
            method.name = name
        if kind is not None:
            method.kind = kind
        return await self._repository.save(method)

    async def remove(self, user: User, method_id: uuid.UUID) -> None:
        """Delete it. Its purchases stay, without a payment method."""
        await self._repository.delete(await self._get(user, method_id))

    async def _get(self, user: User, method_id: uuid.UUID) -> PaymentMethod:
        method = await self._repository.get(user.id, method_id)
        if method is None:
            raise PaymentMethodNotFound(str(method_id))
        return method

    async def check(self, user: User, method_id: uuid.UUID | None) -> uuid.UUID | None:
        """The id back if it's theirs (or None), else PaymentMethodNotFound."""
        if method_id is None:
            return None
        return (await self._get(user, method_id)).id

"""The signed-in person's profile: read, change, delete."""

from dataclasses import dataclass

from db.repositories.user_repository import UserRepository
from db.tables.user import User
from services.errors import DeleteNotConfirmed, UnknownCurrency

RATE_KINDS = ("official", "mep", "card", "own")


@dataclass(frozen=True, slots=True)
class ProfileChanges:
    """Fields to change; None leaves one as it is."""

    display_name: str | None = None
    language: str | None = None
    main_currency: str | None = None
    city: str | None = None
    statement_language: str | None = None
    banks: str | None = None
    about: str | None = None
    rate_kind: str | None = None
    number_format: str | None = None


class ProfileService:
    """Owns the users row of the signed-in person."""

    def __init__(self, users: UserRepository, currencies: tuple[str, ...]) -> None:
        self._users = users
        self._currencies = currencies

    async def update(self, user: User, changes: ProfileChanges) -> User:
        """Apply the given fields."""
        if changes.main_currency is not None and changes.main_currency not in self._currencies:
            raise UnknownCurrency(changes.main_currency)
        for field, value in vars_of(changes).items():
            if value is not None:
                setattr(user, field, value.strip() if isinstance(value, str) else value)
        return await self._users.save(user)

    async def delete(self, user: User, confirmation: str) -> None:
        """Delete the account and everything in it, once they typed their email."""
        if confirmation.strip().lower() != user.email:
            raise DeleteNotConfirmed(str(user.id))
        await self._users.delete(user)


def vars_of(changes: ProfileChanges) -> dict[str, object]:
    """The dataclass as a dict (slots dataclasses have no __dict__)."""
    return {name: getattr(changes, name) for name in changes.__dataclass_fields__}

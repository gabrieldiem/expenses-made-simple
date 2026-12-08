"""Categories: the built-in ones every person has, and the ones they make (Cloud, Kids)."""

import secrets
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from db.repositories.category_repository import CategoryRepository
from db.tables.category import OwnCategory
from db.tables.user import User
from services.catalog import OWN_PREFIX, UNSORTED, load_categories
from services.errors import CategoryNameTaken, CategoryNotFound, UnknownCategory

COLOR_SLOTS = range(1, 9)


@dataclass(frozen=True, slots=True)
class CategoryView:
    """One category as a person has it. `name` is theirs for their own, None for a built-in one
    (the web names those in the person's language)."""

    id: str
    name: str | None
    color: int
    own: bool


def _new_key() -> str:
    return OWN_PREFIX + secrets.token_hex(4)


class CategoryService:
    """Owns `categories`, and says which category ids a person can file things under."""

    def __init__(
        self, repository: CategoryRepository, new_key: Callable[[], str] = _new_key
    ) -> None:
        self._repository = repository
        self._new_key = new_key

    async def _own(self, user: User) -> list[OwnCategory]:
        return await self._repository.list_for(user.id)

    async def list(self, user: User) -> list[CategoryView]:
        """The built-in ones in catalog order, then theirs, oldest first."""
        built_in = [CategoryView(c.id, None, c.color, False) for c in load_categories()]
        own = [CategoryView(c.key, c.name, c.color, True) for c in await self._own(user)]
        return built_in + own

    async def ids(self, user: User) -> tuple[str, ...]:
        """Every id they can file a purchase under (Unsorted isn't one)."""
        return tuple(c.id for c in await self.list(user))

    async def check(self, user: User, category: str) -> str:
        """The id back, or UnknownCategory."""
        if category not in await self.ids(user):
            raise UnknownCategory(category)
        return category

    async def add(self, user: User, name: str, color: int | None = None) -> CategoryView:
        """A new one of theirs. Without a color, it takes the chart slot fewest of their
        categories use."""
        name = name.strip()
        if await self._repository.get_by_name(user.id, name) is not None:
            raise CategoryNameTaken(name)
        slot = color if color is not None and color in COLOR_SLOTS else await self._free_slot(user)
        made = await self._repository.add(
            OwnCategory(user_id=user.id, key=self._new_key(), name=name, color=slot)
        )
        return CategoryView(made.key, made.name, made.color, True)

    async def change(
        self, user: User, key: str, name: str | None, color: int | None
    ) -> CategoryView:
        """Rename it, or give it another chart slot."""
        category = await self._get(user, key)
        if name is not None and name.strip().lower() != category.name.lower():
            if await self._repository.get_by_name(user.id, name.strip()) is not None:
                raise CategoryNameTaken(name)
        if name is not None:
            category.name = name.strip()
        if color is not None and color in COLOR_SLOTS:
            category.color = color
        await self._repository.save(category)
        return CategoryView(category.key, category.name, category.color, True)

    async def remove(self, user: User, key: str) -> None:
        """Delete it. Its merchants become Unsorted; purchases and descriptors filed under it
        follow their merchant again."""
        await self._repository.delete(await self._get(user, key), UNSORTED)

    async def _get(self, user: User, key: str) -> OwnCategory:
        category = await self._repository.get(user.id, key)
        if category is None:
            raise CategoryNotFound(key)
        return category

    async def _free_slot(self, user: User) -> int:
        used = Counter(c.color for c in load_categories())
        used.update(c.color for c in await self._own(user))
        return min(COLOR_SLOTS, key=lambda slot: (used[slot], slot))

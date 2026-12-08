"""Categories and AI providers, read once from resources/."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from services.errors import UnknownCategory, UnknownModel, UnknownProvider

_RESOURCES = Path(__file__).resolve().parent.parent / "resources"
UNSORTED = "unsorted"


@dataclass(frozen=True, slots=True)
class Category:
    """A spending category. `color` is the categorical chart slot (0: the neutral gray)."""

    id: str
    name: str
    color: int


@dataclass(frozen=True, slots=True)
class AiModel:
    """A model a person can pick. `fallbacks`: send server-side refusal fallbacks with it."""

    id: str
    label: str
    tier: str
    fallbacks: bool


@dataclass(frozen=True, slots=True)
class AiProvider:
    """A provider and the models this server offers from it."""

    id: str
    name: str
    key_hint: str
    models: tuple[AiModel, ...]

    def model(self, model_id: str) -> AiModel:
        """The model with this id, or UnknownModel."""
        for model in self.models:
            if model.id == model_id:
                return model
        raise UnknownModel(model_id)


def _read(name: str) -> dict:
    with open(_RESOURCES / name, encoding="utf-8") as f:
        return json.load(f)


@cache
def load_categories() -> tuple[Category, ...]:
    """Every category a purchase can be filed under, in display order. Unsorted isn't one."""
    return tuple(Category(**item) for item in _read("categories.json")["categories"])


@cache
def unsorted_category() -> Category:
    """Where a purchase goes when nobody knows what it was."""
    return Category(**_read("categories.json")["unsorted"])


def category_ids() -> tuple[str, ...]:
    """Ids of the categories a person can pick."""
    return tuple(c.id for c in load_categories())


def check_category(category: str) -> str:
    """The id back, or UnknownCategory."""
    if category not in category_ids():
        raise UnknownCategory(category)
    return category


@cache
def load_providers() -> tuple[AiProvider, ...]:
    """The AI providers this server can call."""
    return tuple(
        AiProvider(
            id=item["id"],
            name=item["name"],
            key_hint=item["key_hint"],
            models=tuple(AiModel(**m) for m in item["models"]),
        )
        for item in _read("ai_providers.json")["providers"]
    )


def provider(provider_id: str) -> AiProvider:
    """The provider with this id, or UnknownProvider."""
    for item in load_providers():
        if item.id == provider_id:
            return item
    raise UnknownProvider(provider_id)

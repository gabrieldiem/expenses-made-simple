"""Categories and AI providers, read once from resources/."""

import json
from dataclasses import dataclass
from decimal import Decimal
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


_MILLION = Decimal(1_000_000)


@dataclass(frozen=True, slots=True)
class Pricing:
    """US dollars per million tokens. A request whose input is over `long_context_tokens` is
    priced entirely at the long rates."""

    input_per_mtok: Decimal
    output_per_mtok: Decimal
    long_context_tokens: int
    long_input_per_mtok: Decimal
    long_output_per_mtok: Decimal

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        """What one request cost, in US dollars."""
        long = input_tokens > self.long_context_tokens
        per_in = self.long_input_per_mtok if long else self.input_per_mtok
        per_out = self.long_output_per_mtok if long else self.output_per_mtok
        return (Decimal(input_tokens) * per_in + Decimal(output_tokens) * per_out) / _MILLION


@dataclass(frozen=True, slots=True)
class AiModel:
    """The model this server uses for a provider, and what it costs."""

    id: str
    label: str
    prices: Pricing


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
            models=tuple(_model(m) for m in item["models"]),
        )
        for item in _read("ai_providers.json")["providers"]
    )


def _model(item: dict) -> AiModel:
    prices = item["prices"]
    return AiModel(
        id=item["id"],
        label=item["label"],
        prices=Pricing(
            input_per_mtok=Decimal(prices["input_per_mtok"]),
            output_per_mtok=Decimal(prices["output_per_mtok"]),
            long_context_tokens=int(prices["long_context_tokens"]),
            long_input_per_mtok=Decimal(prices["long_input_per_mtok"]),
            long_output_per_mtok=Decimal(prices["long_output_per_mtok"]),
        ),
    )


def provider(provider_id: str) -> AiProvider:
    """The provider with this id, or UnknownProvider."""
    for item in load_providers():
        if item.id == provider_id:
            return item
    raise UnknownProvider(provider_id)

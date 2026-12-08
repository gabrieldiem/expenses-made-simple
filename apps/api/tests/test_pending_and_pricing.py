"""Pending imports are forgotten on time; AI calls are priced from the catalog."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from services.catalog import provider
from services.errors import TooManyImports
from services.pending_imports import PendingImports


def test_pending_imports_are_forgotten_after_keep_and_limited_per_person():
    now = [datetime(2026, 12, 8, 12, tzinfo=UTC)]
    store = PendingImports(lambda: now[0], timedelta(minutes=60), 2)
    me, other = uuid.uuid4(), uuid.uuid4()
    first = store.start(me, "a.pdf", "application/pdf", 10)
    store.start(me, "b.pdf", "application/pdf", 10)
    with pytest.raises(TooManyImports):
        store.start(me, "c.pdf", "application/pdf", 10)
    assert store.get(other, first.id) is None
    now[0] += timedelta(minutes=61)
    assert store.get(me, first.id) is None and store.list(me) == []


def test_haiku_is_priced_per_million_tokens_with_the_long_context_rate_above_its_threshold():
    prices = provider("anthropic").model.prices
    assert prices.cost(100_000, 0) == Decimal("0.01")  # at the threshold: still the base rate
    assert prices.cost(12_000, 800) == Decimal("0.0016")
    assert prices.cost(100_001, 1_000) == Decimal("0.0525005")


def test_every_provider_offers_only_haiku_bedrock_at_its_regional_price():
    anthropic, bedrock = provider("anthropic"), provider("bedrock")
    assert (anthropic.model.id, bedrock.model.id) == (
        "claude-haiku-5-5",
        "anthropic.claude-haiku-5-5",
    )
    assert anthropic.model.label == bedrock.model.label == "Claude Haiku 5.5"
    assert bedrock.model.prices.cost(1_000_000, 0) > anthropic.model.prices.cost(1_000_000, 0)
    assert (
        bedrock.endpoint.format(region="us-east-1")
        == "https://bedrock-mantle.us-east-1.api.aws/anthropic"
    )

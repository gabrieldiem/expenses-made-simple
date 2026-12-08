"""Fixtures for HTTP-level tests: signed-in clients, and an AI that answers from a script."""

from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial

import pytest
from httpx import ASGITransport, AsyncClient

from dependencies import build_import_reader, get_ai_gateways, get_import_jobs, logger
from main import app
from services.ai_types import AiCall, Document, MerchantGuess
from services.import_jobs import ImportJobs

# A Wednesday in mid-December 2026, 15:00 UTC: noon in Buenos Aires.
MID_DECEMBER = datetime(2026, 12, 16, 15, tzinfo=UTC)


@dataclass
class FakeGateway:
    """Stands in for a provider: returns `markdown` and `guesses`, or raises `error`."""

    markdown: str = ""
    guesses: dict[str, tuple[str, str, int, str]] = field(default_factory=dict)
    error: Exception | None = None
    calls: list[tuple[str, AiCall, str]] = field(default_factory=list)

    async def check(self, call: AiCall) -> None:
        self.calls.append(("check", call, ""))
        if self.error:
            raise self.error

    async def read_statement(self, call: AiCall, document: Document, system: str) -> str:
        self.calls.append(("read", call, system))
        assert document.data
        if self.error:
            raise self.error
        return self.markdown

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> list[MerchantGuess]:
        self.calls.append(("guess", call, system))
        assert "unsorted" not in categories
        return [MerchantGuess(d, *self.guesses[d]) for d in descriptors if d in self.guesses]


@pytest.fixture
def ai(db_session) -> FakeGateway:
    """The provider every request and import talks to; imports are read before the upload
    answers, in the test's own transaction."""
    gateway = FakeGateway()
    gateways = {"anthropic": gateway}

    @asynccontextmanager
    async def _test_session():
        yield db_session

    app.dependency_overrides[get_ai_gateways] = lambda: gateways
    app.dependency_overrides[get_import_jobs] = lambda: ImportJobs(
        _test_session, partial(build_import_reader, gateways=gateways), logger
    )
    yield gateway
    app.dependency_overrides.pop(get_ai_gateways, None)
    app.dependency_overrides.pop(get_import_jobs, None)


@pytest.fixture
def mid_december(clock):
    """Pin today to Wednesday 16 December 2026."""
    clock.at(MID_DECEMBER)
    return MID_DECEMBER.date()


@pytest.fixture
async def me(client, ai):
    """Gabi, signed in on `client`, with an API key saved."""
    response = await client.post(
        "/api/auth/dev-login", json={"email": "gabi@example.com", "display_name": "Gabi"}
    )
    assert response.status_code == 200
    await client.put("/api/ai/key", json={"api_key": "sk-ant-test-0000-abcd"})
    return response.json()


@pytest.fixture
async def other_client(client):
    """A second browser (own cookie jar) against the same app and test transaction."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as second:
        yield second

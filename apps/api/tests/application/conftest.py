"""Fixtures for HTTP-level tests: signed-in clients, and an AI that answers from a script."""

from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial

import pytest
from httpx import ASGITransport, AsyncClient

from clock import utc_now
from dependencies import (
    build_import_assistant,
    build_import_reader,
    get_ai_gateways,
    get_import_jobs,
    get_pending_imports,
    logger,
)
from main import app
from services.ai_types import AiCall, ChatTurn, Document, MerchantGuess, Reply, Trace, Usage
from services.import_jobs import ImportJobs
from services.pending_imports import PendingImports

# A Wednesday in mid-December 2026, 15:00 UTC: noon in Buenos Aires.
MID_DECEMBER = datetime(2026, 12, 16, 15, tzinfo=UTC)
READ_USAGE = Usage(input_tokens=12_000, output_tokens=800)
GUESS_USAGE = Usage(input_tokens=3_000, output_tokens=400)
ASSIST_USAGE = Usage(input_tokens=5_000, output_tokens=300)
EMPTY_ANSWER = {"message": "Everything looks right.", "actions": [], "questions": []}


def _trace(call: AiCall, system: str, response: str) -> Trace:
    """What a provider would say about a request, for the nerd view."""
    return Trace({"model": call.model, "system": system}, response, "end_turn", "req_1", call.model)


@dataclass
class FakeGateway:
    """Stands in for a provider: returns `markdown` and `guesses`, or raises `error`.
    `sources` keeps what each reading request was given (text, or a Document)."""

    markdown: str = ""
    guesses: dict[str, tuple[str, str, int, str]] = field(default_factory=dict)
    error: Exception | None = None
    calls: list[tuple[str, AiCall, str]] = field(default_factory=list)
    sources: list[Document | str] = field(default_factory=list)
    store: PendingImports | None = None
    # What the assistant answers, in order; once they run out, an answer proposing nothing.
    answers: list[dict] = field(default_factory=list)
    turns: list[list[ChatTurn]] = field(default_factory=list)

    async def check(self, call: AiCall) -> None:
        self.calls.append(("check", call, ""))
        if self.error:
            raise self.error

    async def read_statement(self, call: AiCall, source: Document | str, system: str) -> Reply[str]:
        self.calls.append(("read", call, system))
        self.sources.append(source)
        if self.error:
            raise self.error
        return Reply(self.markdown, READ_USAGE, _trace(call, system, self.markdown))

    async def guess_merchants(
        self, call: AiCall, system: str, descriptors: list[str], categories: list[str]
    ) -> Reply[list[MerchantGuess]]:
        self.calls.append(("guess", call, system))
        if self.error:
            raise self.error
        assert "unsorted" not in categories
        guesses = [MerchantGuess(d, *self.guesses[d]) for d in descriptors if d in self.guesses]
        return Reply(guesses, GUESS_USAGE, _trace(call, system, str(descriptors)))

    async def assist(
        self, call: AiCall, system: str, turns: list[ChatTurn], schema: dict
    ) -> Reply[dict]:
        self.calls.append(("assist", call, system))
        self.turns.append(turns)
        if self.error:
            raise self.error
        assert schema["required"] == ["message", "actions", "questions"]
        answer = self.answers.pop(0) if self.answers else EMPTY_ANSWER
        return Reply(answer, ASSIST_USAGE, _trace(call, system, str(answer)))


@pytest.fixture
def ai(db_session) -> FakeGateway:
    """The provider every request and import talks to, whichever the server runs. Imports are
    read before the upload answers, in the test's own transaction, and kept in a store of their
    own."""
    gateway = FakeGateway(store=PendingImports(utc_now, timedelta(minutes=60), 5))
    gateways = {provider: gateway for provider in ("anthropic", "bedrock", "vertex")}

    @asynccontextmanager
    async def _test_session():
        yield db_session

    app.dependency_overrides[get_ai_gateways] = lambda: gateways
    app.dependency_overrides[get_pending_imports] = lambda: gateway.store
    app.dependency_overrides[get_import_jobs] = lambda: ImportJobs(
        _test_session,
        (
            partial(build_import_reader, gateways=gateways),
            partial(build_import_assistant, gateways=gateways),
        ),
        logger,
    )
    yield gateway
    for dependency in (get_ai_gateways, get_import_jobs, get_pending_imports):
        app.dependency_overrides.pop(dependency, None)


@pytest.fixture
def mid_december(clock):
    """Pin today to Wednesday 16 December 2026."""
    clock.at(MID_DECEMBER)
    return MID_DECEMBER.date()


@pytest.fixture
async def me(client, ai):
    """Gabi, signed in on `client`, with an API key saved and its ZDR confirmed."""
    response = await client.post(
        "/api/auth/dev-login", json={"email": "gabi@example.com", "display_name": "Gabi"}
    )
    assert response.status_code == 200
    await client.put("/api/ai/key", json={"api_key": "sk-ant-test-0000-abcd"})
    await client.put("/api/ai", json={"zdr_confirmed": True})
    return response.json()


@pytest.fixture
async def other_client(client):
    """A second browser (own cookie jar) against the same app and test transaction."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as second:
        yield second

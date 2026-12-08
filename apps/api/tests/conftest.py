"""Shared test fixtures for the expense-simple API test suite."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

# Load .env first (it never overrides real env vars, e.g. CI's), so the defaults below only fill
# what neither provides. Settings._validate() runs at import time through `dependencies.py`. Set safe values BEFORE any
# test module imports the app. The database name is forced (not setdefault) so a developer's .env
# can never point the suite at the dev database: every test rolls back, but migrations do not.
load_dotenv()  # searches upward from this file: finds the repo-root .env, if any
os.environ.setdefault("POSTGRES_PASSWORD", "expenses")
os.environ.setdefault("SESSION_SECRET", "test-session-secret-at-least-32-characters")
os.environ.setdefault("ENCRYPTION_SECRET", "test-encryption-secret-at-least-32-characters")
os.environ["APP_ENV"] = "test"
# Under pytest-xdist each worker has its own database (expenses_test_gw0, …), created and migrated
# on first use, so workers never share rows, advisory locks or a migration.
_WORKER = os.getenv("PYTEST_XDIST_WORKER")
_TEST_DB = os.getenv("TEST_POSTGRES_DB", "expenses_test")
os.environ["POSTGRES_DB"] = f"{_TEST_DB}_{_WORKER}" if _WORKER else _TEST_DB
os.environ["RUN_MIGRATIONS_ON_STARTUP"] = "false"
# Forced so a developer's .env can never make the suite talk to Google or spend AI credit.
os.environ["DEV_LOGIN_ENABLED"] = "true"
os.environ["GOOGLE_CLIENT_ID"] = "test-client-id"
os.environ["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
os.environ["PUBLIC_URL"] = "https://app.example.com"
os.environ["ALLOWED_EMAILS"] = ""
# The AI setup is the tests' own: Anthropic, no server keys, nothing vouched for. A developer's
# .env (a Bedrock or Google Cloud setup) must not change what the tests expect.
for _name, _value in {
    "AI_PROVIDER": "anthropic",
    "AI_MODEL": "",
    "ANTHROPIC_API_KEY": "",
    "ANTHROPIC_KEY_HAS_ZDR": "false",
    "AWS_BEARER_TOKEN_BEDROCK": "",
    "BEDROCK_REGION": "us-east-1",
    "BEDROCK_NO_DATA_RETENTION": "false",
    "VERTEX_PROJECT_ID": "",
    "VERTEX_LOCATION": "global",
    "VERTEX_NO_DATA_RETENTION": "false",
    "GOOGLE_CREDENTIALS_JSON": "",
}.items():
    os.environ[_name] = _value
os.environ["CALENDAR_TIME_ZONE"] = "America/Argentina/Buenos_Aires"

# pylint: disable=wrong-import-position,redefined-outer-name
from typing import AsyncIterator, Iterator  # noqa: E402

import asyncpg  # noqa: E402
import pytest  # noqa: E402
import uvloop  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config as AlembicConfig  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession  # noqa: E402

from clock import reset_clock, start_clock_at  # noqa: E402
from dependencies import engine, get_session, settings  # noqa: E402
from main import app  # noqa: E402

_ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Allow sockets to loopback and the test database host only (pytest-socket)."""
    hosts = {"127.0.0.1", "::1", "localhost", settings.postgres_host}
    config.option.allow_hosts = ",".join(sorted(hosts))


def pytest_asyncio_loop_factories(config: pytest.Config, item: pytest.Item):
    """Run the suite on uvloop, the loop uvicorn runs on in production."""
    del config, item
    return {"uvloop": uvloop.new_event_loop}


async def _ensure_test_database() -> None:
    """CREATE DATABASE for this run (or worker) the first time, through the maintenance database."""
    connection = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", settings.postgres_db
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{settings.postgres_db}"')
    finally:
        await connection.close()


def _migrate_test_database() -> None:
    config = AlembicConfig(str(_ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.upgrade(config, "head")


# A Wednesday at 15:00 UTC, noon in Buenos Aires.
_WEDNESDAY = datetime(2026, 1, 7, 15, tzinfo=UTC)


def mid_week_near(moment: datetime) -> datetime:
    """The Wednesday 15:00 UTC nearest `moment`: at least two days from where any week
    starts or ends in any time zone, and never more than 3.5 days from the
    database's own now(), which column defaults read and the suite can't move."""
    return _WEDNESDAY + timedelta(weeks=round((moment - _WEDNESDAY) / timedelta(weeks=1)))


@pytest.fixture(scope="session")
def clock_start() -> datetime:
    """Where every test's clock starts. TEST_CLOCK_START (ISO 8601 with an offset) pins it, to
    run the suite as if it were another moment, such as the one a failure happened at."""
    pinned = os.getenv("TEST_CLOCK_START")
    if not pinned:
        return mid_week_near(datetime.now(UTC))
    moment = datetime.fromisoformat(pinned)
    if moment.tzinfo is None:
        raise ValueError("TEST_CLOCK_START needs an offset, like 2026-12-09T12:00:00-03:00")
    return moment


class Clock:
    """The app's clock in a test: it starts at clock_start and ticks like the real one."""

    def at(self, moment: datetime) -> None:
        """Move it, so the test runs as if it were `moment` (keeps ticking from there)."""
        start_clock_at(moment)


@pytest.fixture(autouse=True)
def clock(clock_start: datetime) -> Iterator[Clock]:
    """Every test runs mid-week, not at the real time, so none depends on when the suite runs.
    Move it with clock.at()."""
    start_clock_at(clock_start)
    yield Clock()
    reset_clock()


@pytest.fixture(scope="session")
async def migrated_database() -> None:
    """Create and migrate the test database once per session."""
    await _ensure_test_database()
    await asyncio.to_thread(_migrate_test_database)


@pytest.fixture
async def db_connection(migrated_database) -> AsyncIterator[AsyncConnection]:
    """A connection inside an outer transaction that is always rolled back."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        try:
            yield connection
        finally:
            await transaction.rollback()


@pytest.fixture
async def db_session(db_connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    """A session whose commits become savepoints of the rolled-back outer transaction."""
    session = AsyncSession(
        bind=db_connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    try:
        yield session
    finally:
        await session.close()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """HTTP client against the app, with every request sharing the test's session."""

    async def _override_session() -> AsyncIterator[AsyncSession]:
        # Like get_session: commit a request that succeeds, roll back one that fails. Each commit
        # here only releases a savepoint, and a rollback goes back to it, so a refused request
        # leaves nothing behind, as in production, and the test's transaction still rolls back.
        try:
            yield db_session
            await db_session.commit()
        except BaseException:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_session] = _override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()

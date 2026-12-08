# CLAUDE.md: api

FastAPI service (Python 3.13, Poetry) that owns every expense-simple rule: accounts, purchases in any currency, exchange rates, merchant memory, statement imports read by AI, and every number the overview shows. Postgres through SQLAlchemy 2 (async, asyncpg) with Alembic migrations.

The structure and conventions copy gymbros (`gabrieldiem/gymbros`, `apps/api`). When in doubt, do what it does.

## Commands

```bash
poetry install
cd src && uvicorn main:app --host 0.0.0.0 --port 8080 --reload     # native dev (needs `docker compose -f ../../docker-compose-dev.yaml up -d postgres` and the root .env loaded)
poetry run pytest -m "not skip" -n auto --dist worksteal          # needs the same postgres; an expenses_test_gwN database per worker
poetry run pytest tests/application/test_import_endpoints.py -k memory
poetry run alembic upgrade head
poetry run alembic revision --autogenerate -m "add budgets table"
pre-commit run --all-files     # black (line length 100), pylint, mypy --check-untyped-defs
cd src && python cli.py seed-demo --reset                          # demo account (refuses in production)
```

Natively, load the root `.env` first: `set -a && . ../../.env && set +a`.

## Layers

```
routes/       → FastAPI routers. HTTP concerns only: parse, authorize, call a service, map errors to status codes
services/     → Business logic. Pure rule modules (money, descriptor, markdown_table, recurring, overview_rules, prompts) plus services that read and write through repositories
models/       → Pydantic request/response models (the API contract)
db/           → SQLAlchemy tables, async session, repositories (all SQL lives here)
clients/      → External services: Google OAuth, the AI provider (Anthropic SDK)
controller/   → root and /health
resources/    → content as data: categories, AI providers and models, the demo account
```

- `src/main.py`: FastAPI app, `lifespan` (run migrations in dev, dispose the engine), routers mounted under `/api`.
- `src/settings.py`: env vars merged with `settings.json` (tuning: currencies, AI defaults, overview, recurring detection), with a fail-fast `_validate()`. Any tuning key can be overridden by its flattened uppercase env name (`AI_ASK_BELOW=85`).
- `src/dependencies.py`: module-level singletons (settings, logger, engine, secret box, AI gateways) plus `Depends` providers.

## Rules that hold everywhere in the api

- **Money is an integer in minor units with its currency next to it.** Never a float, never stored converted. A purchase keeps the currency it was charged in; totals convert at read time with the rate of the purchase's own month (`services/money.py`, `services/conversion.py`). A month without a rate uses the closest month that has one.
- **The api computes every number the web shows.** Totals, comparisons, recurring charges, insights, the pace projection: `services/overview_rules.py` (pure) assembled by `services/overview_service.py`. The web never adds money up.
- **The AI only copies and guesses; the api decides.** The vision model returns a markdown table and nothing else; `services/markdown_table.py` parses dates, amounts and currencies. The merchant model returns structured guesses; anything outside the catalog, or under the confidence floor, is filed as Unsorted. Never trust a model's arithmetic or categories without checking them here.
- **Every AI call goes through `services/ai_types.AiGateway`.** Services never import a provider SDK. A new provider is a gateway in `clients/` registered in `dependencies.ai_gateways` plus its models in `resources/ai_providers.json`.
- **The prompts are data the person can see.** `services/prompts.py` builds them as segments, and `GET /api/ai/prompts/{kind}` returns the same segments the model gets. Don't build a prompt anywhere else, and mark what came from the person as `personal`.
- **API keys are sealed with `SecretBox` and never returned**, only their last four characters. Logs never carry a key, a file or a prompt.
- **Imports read in the background.** The upload answers 202 and `ImportJobs` reads in a session of its own. A failure ends the import in `failed` with a code (`import_reader.FAILURE_CODES`), never an exception the person can't see. The uploaded file is dropped once read.
- **Keys, not prose.** Errors are `{"detail": {"code": "..."}}` (mapped in `routes/errors.py`), insights are `{key, vars}`. The one exception is the AI's `reason` for a guess, which the model writes in the person's language.
- **Days are in `calendar.time_zone`** (`dependencies.today()`). Timestamps are stored in UTC.

## Migrations must survive a rollback

A failed deploy restores the previous image against a database the new image may already have migrated. On start, an image that finds a revision it doesn't know logs a warning and runs anyway (`db/migrate.py`), so **the previous version has to keep working on the new schema**:

- Add first, remove later: new columns are nullable or have a server default. Drop or rename a column only in a release after the code stopped using it.
- A migration that can't follow this needs a plan first: tell the user.

## Engineering rules

### FastAPI

- Every handler is `async def`. Wrap blocking I/O in `asyncio.to_thread()`.
- Use `Depends()` for shared logic. Routes take the session and current user through `Depends`.
- Type every endpoint with `response_model`, status codes and Pydantic models. Never return raw dicts (health, root and the JSON export excepted).
- Services return values or raise domain exceptions, **never `HTTPException`**. Routes translate them.
- Use the `lifespan` pattern only, never `@app.on_event`.
- Authorize at the repository boundary: every lookup takes the user id, and someone else's row is a 404.

### Code style

- Early returns. Functions under 20 lines. One class per file.
- Verb-noun names.
- Immutable by default: `@dataclass(frozen=True, slots=True)` for data containers.
- Fail fast: validate early, raise domain-specific exceptions, no bare `except`.

### Design

- Dependency injection via the constructor: services receive repositories and clients through `__init__`.
- Depend on a Protocol and keep interfaces small (`AiGateway`).
- Pass `now` / `today` in. Only `clock.py` reads the wall clock.

### Testing

- `pytest`, `pytest-asyncio`, `pytest-socket` (network disabled; only loopback and the test database host).
- Pure rules (money, descriptors, the markdown parser, recurring, prompts) get unit tests with no database.
- `tests/application/` hits the app with `httpx.AsyncClient` against a real Postgres. Each test runs in a rolled-back transaction; each request in a savepoint of it.
- The AI is the `ai` fixture (`FakeGateway`): set `ai.markdown`, `ai.guesses` or `ai.error`. Imports are read inline, before the upload answers, in the test's transaction. Tests never reach a real provider.
- Tests never read the wall clock. The autouse `clock` fixture starts mid-week; tests about months pin a date with `mid_december` or `clock.at(...)`.

## Anti-patterns

- ❌ Business logic in routes or repositories
- ❌ Floats for money, or storing a converted amount
- ❌ Calling a provider SDK outside `clients/`, or building a prompt outside `services/prompts.py`
- ❌ Returning or logging an API key, an uploaded file or a prompt
- ❌ Translated prose in the DB or the API (send keys plus variables)
- ❌ Naive datetimes
- ❌ Catching `Exception` without re-raising or handling it (the background job runner is the one deliberate exception)

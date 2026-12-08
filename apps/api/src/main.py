"""Main entrypoint for the expense-simple API."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from access_log import hide_secret_queries
from controller import general
from dependencies import engine, logger, settings
from routes import (
    admin,
    ai,
    auth,
    catalog,
    categories,
    imports,
    me,
    merchants,
    overview,
    payment_methods,
    rates,
    transactions,
)
from routes.errors import handle_domain_error
from services.errors import DomainError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Migrate (dev only), then dispose of the engine's connection pool on shutdown."""
    logger.info("Starting expense-simple-api (env=%s)...", settings.app_env)
    if settings.run_migrations_on_startup:
        # Imported here: Alembic costs memory per process, and production migrates before uvicorn.
        from db.migrate import run_migrations  # pylint: disable=import-outside-toplevel

        await asyncio.to_thread(run_migrations)
        logger.info("Database migrated to head")
    yield
    logger.info("Shutting down expense-simple-api...")
    await engine.dispose()


hide_secret_queries()

# Docs under /api, so the nginx and Vite proxies reach them like any other route.
_DOCS = settings.api_docs_enabled
app: FastAPI = FastAPI(
    title="expense-simple-api",
    description=(
        "Expenses made simple: purchases in any currency, statement imports read by AI, and a "
        "merchant memory that learns what each card descriptor means.\n\n"
        "**Signing in.** Routes with a lock need a session. In a browser signed in to the app, "
        "requests from this page already carry it. Anywhere else, copy the value of your "
        "`expenses_session` cookie and paste it under **Authorize** → *session token*.\n\n"
        "**Money** is always an integer in minor units (cents) of the currency next to it."
    ),
    lifespan=lifespan,
    docs_url="/api/docs" if _DOCS else None,
    redoc_url="/api/redoc" if _DOCS else None,
    openapi_url="/api/openapi.json" if _DOCS else None,
)

# Root and health at `/` for the container HEALTHCHECK; the same router under `/api` for the
# browser, which only ever reaches the API through the nginx (or Vite) `/api` proxy.
app.include_router(general.router)
app.include_router(general.router, prefix="/api", include_in_schema=False)
app.add_exception_handler(DomainError, handle_domain_error)

for module in (
    auth,
    me,
    catalog,
    categories,
    ai,
    payment_methods,
    rates,
    transactions,
    merchants,
    imports,
    overview,
    admin,
):
    app.include_router(module.router, prefix="/api")

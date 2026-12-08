"""Application initializers."""

import logging
from logging import Logger

from settings import Settings

APP_ENV_DEVELOPMENT: str = "development"
_DEV_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_PROD_FORMAT = '{"t":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}'


def init_logger(settings: Settings) -> Logger:
    """Configure the root logger once and return the app logger."""
    handler = logging.StreamHandler()
    is_dev = settings.app_env == APP_ENV_DEVELOPMENT
    handler.setFormatter(logging.Formatter(_DEV_FORMAT if is_dev else _PROD_FORMAT))

    # Module-level loggers (services.*, db.*) propagate through the same handler and level.
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # Never log what goes to or comes from the AI: the SDK logs request and response bodies at
    # DEBUG (ANTHROPIC_LOG=debug), and the HTTP clients log every request at INFO. Pinned here so
    # neither LOG_LEVEL nor ANTHROPIC_LOG can turn them on. pypdf warns quoting document parts.
    for name in ("httpx", "httpx2", "anthropic", "anthropic._base_client", "pypdf"):
        logging.getLogger(name).setLevel(logging.ERROR)
    # Alembic announces every autogenerate plugin at import time; WARNING+ still surfaces.
    logging.getLogger("alembic.runtime.plugins").setLevel(logging.WARNING)

    logger = logging.getLogger("expenses")
    logger.setLevel(settings.log_level)
    return logger

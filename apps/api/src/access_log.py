"""Keep secrets that arrive in a query string out of uvicorn's access log."""

import logging

# Paths whose query string carries a secret: Google's one-time sign-in code and state. Their
# requests are logged with the query hidden. nginx.conf in apps/web hides the same ones.
SECRET_QUERY_PATHS = frozenset({"/api/auth/google/callback"})
HIDDEN = "[hidden]"


class HideSecretQueries(logging.Filter):
    """Rewrite uvicorn's access record (client, method, path?query, version, status)."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path, query, _ = args[2].partition("?")
            if query and path.rstrip("/") in SECRET_QUERY_PATHS:
                record.args = (args[0], args[1], f"{path}?{HIDDEN}", args[3], args[4])
        return True


def hide_secret_queries() -> None:
    """Add the filter to uvicorn's access logger, once."""
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, HideSecretQueries) for f in access.filters):
        access.addFilter(HideSecretQueries())

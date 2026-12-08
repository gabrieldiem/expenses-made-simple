"""Ids in paths and bodies: a malformed one is a 404 for the thing it names, not a 500."""

import uuid

from services.errors import DomainError


def parse_id(value: str | None, missing: type[DomainError]) -> uuid.UUID | None:
    """None stays None; anything that isn't a UUID raises `missing`."""
    if value is None:
        return None
    try:
        return uuid.UUID(value)
    except ValueError as error:
        raise missing(value) from error


def require_id(value: str, missing: type[DomainError]) -> uuid.UUID:
    """Like parse_id, for a value that's always there."""
    parsed = parse_id(value, missing)
    assert parsed is not None
    return parsed

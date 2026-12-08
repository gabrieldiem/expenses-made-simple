"""Data containers for the auth service."""

from dataclasses import dataclass

from db.tables.user import User


@dataclass(frozen=True, slots=True)
class DevLogin:
    """An email-only sign-in for the demo account, already validated by the API model."""

    email: str
    language: str = "en"
    display_name: str | None = None


@dataclass(frozen=True, slots=True)
class LoggedIn:
    """A user, the raw session token to put in the cookie, and whether the account is new."""

    user: User
    token: str
    created: bool = False

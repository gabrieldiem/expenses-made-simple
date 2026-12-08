"""Accounts and sessions: Google sign-in, dev login, log out, resolve the session cookie."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from db.repositories.session_repository import SessionRepository
from db.repositories.user_repository import UserRepository
from db.tables.user import User
from services.auth_types import DevLogin, LoggedIn
from services.errors import GoogleSignInFailed, NotAuthenticated, SignUpClosed
from services.google_identity import GoogleIdentity
from services.session_tokens import SessionTokens

_MAX_NAME = 40


@dataclass(frozen=True, slots=True)
class NewAccount:
    """What a new account starts with."""

    main_currency: str
    may_sign_up: Callable[[str], bool]


class AuthService:
    """Owns accounts and sessions. Never sees HTTP; the route sets the cookie."""

    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        tokens: SessionTokens,
        session_ttl: timedelta,
        now: Callable[[], datetime],
        new_account: NewAccount,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._users = users
        self._sessions = sessions
        self._tokens = tokens
        self._session_ttl = session_ttl
        self._now = now
        self._new_account = new_account

    async def sign_in_with_google(self, identity: GoogleIdentity, language: str) -> LoggedIn:
        """Find the account by Google id, else link one by verified email, else create one."""
        user = await self._users.get_by_google_sub(identity.sub)
        if user is not None:
            return await self._start_session(user)
        user = await self._users.get_by_email(identity.email)
        if user is not None:
            # A different Google account now owns this address: never hand it the old account.
            if user.google_sub is not None:
                raise GoogleSignInFailed("the email is linked to another Google account")
            user.google_sub = identity.sub
            return await self._start_session(await self._users.save(user))
        user = await self._add_user(identity.email, identity.display_name, language, identity.sub)
        return await self._start_session(user, created=True)

    async def dev_log_in(self, login: DevLogin) -> LoggedIn:
        """Sign in by email alone, creating the account. The route only allows this outside prod."""
        email = login.email.lower()
        user = await self._users.get_by_email(email)
        if user is not None:
            return await self._start_session(user)
        user = await self._add_user(
            email, login.display_name or email.split("@")[0].title(), login.language
        )
        return await self._start_session(user, created=True)

    async def _add_user(
        self, email: str, display_name: str, language: str, google_sub: str | None = None
    ) -> User:
        if not self._new_account.may_sign_up(email):
            raise SignUpClosed(email)
        return await self._users.add(
            User(
                email=email,
                google_sub=google_sub,
                display_name=display_name.strip()[:_MAX_NAME].strip() or email.split("@")[0],
                language=language,
                main_currency=self._new_account.main_currency,
                city="",
                statement_language="",
                banks="",
                about="",
                rate_kind="official",
            )
        )

    async def log_out(self, token: str | None) -> None:
        """End the session, if there is one."""
        if token:
            await self._sessions.delete(self._tokens.hash(token))

    async def user_id_of(self, token: str | None):
        """The account behind a session token, if it's still valid (None otherwise)."""
        if not token:
            return None
        return await self._sessions.get_user_id(self._tokens.hash(token), self._now())

    async def authenticate(self, token: str | None) -> User:
        """The user behind a session token, or NotAuthenticated."""
        if not token:
            raise NotAuthenticated()
        user_id = await self._sessions.get_user_id(self._tokens.hash(token), self._now())
        user = await self._users.get(user_id) if user_id else None
        if user is None:
            raise NotAuthenticated()
        return user

    async def _start_session(self, user: User, created: bool = False) -> LoggedIn:
        # Logins are rare and the table is small, so this is where expired rows get cleaned up.
        await self._sessions.delete_expired(self._now())
        token = self._tokens.new_token()
        await self._sessions.add(self._tokens.hash(token), user.id, self._now() + self._session_ttl)
        return LoggedIn(user=user, token=token, created=created)

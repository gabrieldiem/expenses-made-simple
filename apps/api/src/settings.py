"""Configuration settings for the application.

Defaults live on the class, `settings.json` (nested, flattened to underscore-joined names)
overrides them, and environment variables override both. Secrets and infrastructure (database,
session and encryption secrets) are env-only. `_validate()` fails fast at import time.
"""

import base64
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

load_dotenv()

APP_ENVS = ("development", "test", "production")
# Claude Haiku 5.5 on Google Cloud is served from global or multi-region endpoints only.
VERTEX_LOCATIONS = ("global", "us", "eu")


def _google_credentials(text: str) -> dict[str, Any] | None:
    """GOOGLE_CREDENTIALS_JSON: the JSON itself, or base64 of it (fits on one .env line). The error
    never quotes the value, since it's a secret."""
    text = text.strip()
    if not text:
        return None
    try:
        raw = text if text.startswith("{") else base64.b64decode(text, validate=True).decode()
        info = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("GOOGLE_CREDENTIALS_JSON isn't JSON or base64 of JSON") from error
    if not isinstance(info, dict) or "type" not in info:
        raise ValueError("GOOGLE_CREDENTIALS_JSON isn't a Google credentials file")
    return info


class Settings:
    # pylint: disable=too-many-instance-attributes
    """Application settings: env-only infrastructure plus settings.json tuning."""

    # --- Env-only: secrets & infrastructure ---
    log_level: str = "INFO"
    app_env: str = "development"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "expenses"
    postgres_password: str = ""
    postgres_db: str = "expenses"
    session_secret: str = ""
    encryption_secret: str = ""
    cookie_secure: bool = False
    run_migrations_on_startup: bool = False
    # Connections the api keeps open, and how many more it may open under load. Each one is a
    # Postgres backend process, so keep this under postgres's max_connections.
    db_pool_size: int = 4
    db_max_overflow: int = 4
    # Swagger UI and the OpenAPI spec under /api. API_DOCS_ENABLED=false turns them off.
    api_docs_enabled: bool = True
    # Where browsers reach the app. Google redirects back here, so it never comes from a header.
    public_url: str = "http://localhost:5173"
    google_client_id: str = ""
    google_client_secret: str = ""
    # Email-only sign-in for the demo account. Never in production (see _validate).
    dev_login_enabled: bool = False
    # Who may create an account. Empty: anyone who can sign in with Google.
    allowed_emails: frozenset[str] = frozenset()
    # Who sees the backoffice: every account's AI spend. Nobody when empty.
    admin_emails: frozenset[str] = frozenset()
    # A server-wide key for people who haven't saved their own, and whether the operator says
    # its organization has Zero Data Retention.
    anthropic_api_key: str = ""
    anthropic_key_has_zdr: bool = False
    # Amazon Bedrock: an API key (bearer token) from the Bedrock console, its region, and
    # whether the AWS account's data retention is set to "No data retention".
    bedrock_api_key: str = ""
    bedrock_region: str = "us-east-1"
    bedrock_no_data_retention: bool = False
    # Google Cloud (Vertex AI): the project, the location (global, us or eu), and whether the
    # operator vouches that nothing retains data (Standard use cases, no request logging), and the
    # Google credentials themselves: GOOGLE_CREDENTIALS_JSON, a credentials JSON (a service
    # account key, a `gcloud` sign-in...) as is or base64-encoded. Never logged or returned.
    vertex_project_id: str = ""
    vertex_location: str = "global"
    vertex_no_data_retention: bool = False
    google_credentials: dict[str, Any] | None = None

    # --- Tuning (settings.json, env overrides) ---
    # Where "today" is: which day a purchase falls on and when a month ends.
    calendar_time_zone: str = "America/Argentina/Buenos_Aires"

    money_currencies: str = "ARS,USD,EUR,BRL"
    money_default_currency: str = "ARS"

    # Who runs the models (resources/ai_providers.json): anthropic, bedrock or vertex. Bedrock
    # offers Claude Haiku 5.5 and Kimi K2.5; the others Claude Haiku 5.5 only.
    ai_provider: str = "anthropic"
    # The model people get until they pick one in Settings; empty for the provider's first.
    ai_model: str = ""
    # Refuse to send a statement until whoever's key pays has said their Anthropic organization
    # has Zero Data Retention (a contract with Anthropic; the API can't confirm it).
    ai_require_zdr: bool = True
    # A guess below this confidence (0 to 100) waits for the person instead of being accepted.
    ai_ask_below: int = 90
    ai_max_file_mb: int = 20
    ai_reading_max_tokens: int = 16000
    ai_merchant_max_tokens: int = 8000
    # How many confirmed merchants the merchant prompt lists, most used first.
    ai_known_merchants_in_prompt: int = 200

    overview_months: int = 6
    overview_top_merchants: int = 5

    recurring_min_months: int = 2
    recurring_day_tolerance: int = 3
    recurring_amount_tolerance_pct: int = 25

    # Imports live in memory only. One never added or discarded is forgotten after this long.
    imports_keep_minutes: int = 60
    imports_max_pending: int = 5

    session_cookie_name: str = "expenses_session"
    session_max_age_days: int = 30

    # Every tuning attribute declared above. `locals()` is the class namespace at this point.
    _JSON_KEYS = frozenset(
        key
        for key in list(locals())
        if key.startswith(
            ("calendar_", "money_", "ai_", "overview_", "recurring_", "imports_", "session_")
        )
        and key != "session_secret"
    )

    def __init__(self) -> None:
        settings_json_path = Path(__file__).resolve().parent.parent / "settings.json"
        self._load_from_json(settings_json_path)
        self._load_from_env()
        self._validate()

    def _load_from_json(self, settings_json_path: Path) -> None:
        """Apply recognized settings.json keys; warn about unknown ones instead of dropping them."""
        if not settings_json_path.is_file():
            return
        with open(settings_json_path, encoding="utf-8") as f:
            flat = self._flatten(json.load(f))
        unknown = sorted(set(flat) - self._JSON_KEYS)
        if unknown:
            logging.getLogger(__name__).warning(
                "Ignoring unrecognized settings.json keys: %s", ", ".join(unknown)
            )
        for key in self._JSON_KEYS & set(flat):
            setattr(self, key, flat[key])

    @staticmethod
    def _flatten(data: Dict[str, Any]) -> Dict[str, Any]:
        """`{"ai": {"ask_below": 90}}` becomes `{"ai_ask_below": 90}`."""
        flat: Dict[str, Any] = {}

        def _walk(prefix: str, section: Dict[str, Any]) -> None:
            for key, value in section.items():
                if isinstance(value, dict):
                    _walk(f"{prefix}{key}_", value)
                else:
                    flat[f"{prefix}{key}"] = value

        _walk("", data)
        return flat

    @staticmethod
    def _env_bool(key: str, default: bool) -> bool:
        """Read an env var as bool (truthy: 1/true/yes/on), falling back to default."""
        value = os.getenv(key, "")
        if not value:
            return default
        return value.strip().lower() in ("1", "true", "yes", "on")

    @staticmethod
    def _env_int(key: str, default: int) -> int:
        """Read an env var as int, falling back to default if unset or empty."""
        value = os.getenv(key, "")
        return int(value) if value else default

    @staticmethod
    def _env_set(key: str) -> frozenset[str]:
        """A comma-separated list of emails, lower-cased, blanks dropped."""
        return frozenset(
            item.strip().lower() for item in os.getenv(key, "").split(",") if item.strip()
        )

    def _env_override(self, key: str) -> Any:
        """`AI_ASK_BELOW=85` overrides `ai_ask_below`, keeping the attribute's type."""
        current = getattr(self, key)
        if isinstance(current, bool):
            return self._env_bool(key.upper(), current)
        if isinstance(current, int):
            return self._env_int(key.upper(), current)
        return os.getenv(key.upper(), "") or current

    def _load_from_env(self) -> None:
        """Load env vars. Infrastructure first, then any tuning key as an UPPERCASE override."""
        self.log_level = os.getenv("LOG_LEVEL", "") or self.log_level
        self.app_env = os.getenv("APP_ENV", "") or self.app_env
        self.api_docs_enabled = self._env_bool("API_DOCS_ENABLED", self.api_docs_enabled)
        self.postgres_host = os.getenv("POSTGRES_HOST", "") or self.postgres_host
        self.postgres_port = self._env_int("POSTGRES_PORT", self.postgres_port)
        self.postgres_user = os.getenv("POSTGRES_USER", "") or self.postgres_user
        self.postgres_password = os.getenv("POSTGRES_PASSWORD", self.postgres_password)
        self.postgres_db = os.getenv("POSTGRES_DB", "") or self.postgres_db
        self.session_secret = os.getenv("SESSION_SECRET", self.session_secret)
        self.encryption_secret = os.getenv("ENCRYPTION_SECRET", self.encryption_secret)
        self.cookie_secure = self._env_bool("COOKIE_SECURE", self.cookie_secure)
        self.run_migrations_on_startup = self._env_bool(
            "RUN_MIGRATIONS_ON_STARTUP", self.run_migrations_on_startup
        )
        self.db_pool_size = self._env_int("DB_POOL_SIZE", self.db_pool_size)
        self.db_max_overflow = self._env_int("DB_MAX_OVERFLOW", self.db_max_overflow)
        self.public_url = (os.getenv("PUBLIC_URL", "") or self.public_url).rstrip("/")
        self.google_client_id = os.getenv("GOOGLE_CLIENT_ID", self.google_client_id)
        self.google_client_secret = os.getenv("GOOGLE_CLIENT_SECRET", self.google_client_secret)
        self.dev_login_enabled = self._env_bool("DEV_LOGIN_ENABLED", self.dev_login_enabled)
        self.allowed_emails = self._env_set("ALLOWED_EMAILS")
        self.admin_emails = self._env_set("ADMIN_EMAILS")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", self.anthropic_api_key).strip()
        self.anthropic_key_has_zdr = self._env_bool(
            "ANTHROPIC_KEY_HAS_ZDR", self.anthropic_key_has_zdr
        )
        self.bedrock_api_key = os.getenv("AWS_BEARER_TOKEN_BEDROCK", self.bedrock_api_key).strip()
        self.bedrock_region = os.getenv("BEDROCK_REGION", self.bedrock_region).strip()
        self.bedrock_no_data_retention = self._env_bool(
            "BEDROCK_NO_DATA_RETENTION", self.bedrock_no_data_retention
        )
        self.vertex_project_id = os.getenv("VERTEX_PROJECT_ID", self.vertex_project_id).strip()
        self.vertex_location = os.getenv("VERTEX_LOCATION", self.vertex_location).strip()
        self.vertex_no_data_retention = self._env_bool(
            "VERTEX_NO_DATA_RETENTION", self.vertex_no_data_retention
        )
        self.google_credentials = _google_credentials(os.getenv("GOOGLE_CREDENTIALS_JSON", ""))
        for key in self._JSON_KEYS:
            setattr(self, key, self._env_override(key))

    def _validate(self) -> None:
        """Fail-fast validation for values with a fixed domain."""
        if self.app_env not in APP_ENVS:
            raise ValueError(f"Invalid APP_ENV={self.app_env!r}; expected one of {APP_ENVS}")
        if not self.postgres_password:
            raise ValueError("POSTGRES_PASSWORD is required")
        if not self.session_secret:
            raise ValueError("SESSION_SECRET is required")
        if not self.encryption_secret:
            raise ValueError("ENCRYPTION_SECRET is required")
        if self.app_env == "production":
            self._validate_production()
        self._validate_money()
        try:
            ZoneInfo(self.calendar_time_zone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("calendar.time_zone must be an IANA time zone") from error
        if not 0 <= self.ai_ask_below <= 100:
            raise ValueError("ai.ask_below must be between 0 and 100")
        if self.ai_max_file_mb < 1 or self.ai_max_file_mb > 30:
            raise ValueError("ai.max_file_mb must be between 1 and 30 (the API takes 32 MB)")
        if self.overview_months < 2 or self.overview_top_merchants < 1:
            raise ValueError("overview.months must be at least 2, top_merchants at least 1")
        if self.recurring_min_months < 2:
            raise ValueError("recurring.min_months must be at least 2")
        self._validate_model()
        if self.imports_keep_minutes < 5 or self.imports_max_pending < 1:
            raise ValueError("imports.keep_minutes must be at least 5, max_pending at least 1")

    def _validate_model(self) -> None:
        """The provider must be one resources/ai_providers.json offers."""
        # pylint: disable=import-outside-toplevel
        from services.catalog import provider
        from services.errors import UnknownModel, UnknownProvider

        try:
            offered = provider(self.ai_provider)
            if self.ai_model:
                offered.model(self.ai_model)
        except (UnknownProvider, UnknownModel) as error:
            raise ValueError(f"ai.provider / ai.model aren't offered: {error}") from error
        if not re.fullmatch(r"[a-z]{2}(-[a-z]+)+-\d", self.bedrock_region):
            raise ValueError("BEDROCK_REGION must be an AWS region like us-east-1")
        if self.vertex_location not in VERTEX_LOCATIONS:
            raise ValueError(f"VERTEX_LOCATION must be one of {VERTEX_LOCATIONS}")
        if self.ai_provider == "vertex" and not self.vertex_project_id:
            raise ValueError("AI_PROVIDER=vertex needs VERTEX_PROJECT_ID")

    def _validate_production(self) -> None:
        if len(self.session_secret) < 32 or len(self.encryption_secret) < 32:
            raise ValueError(
                "SESSION_SECRET and ENCRYPTION_SECRET need 32+ characters in production"
            )
        if self.session_secret == self.encryption_secret:
            raise ValueError("SESSION_SECRET and ENCRYPTION_SECRET must differ")
        if self.dev_login_enabled:
            raise ValueError("DEV_LOGIN_ENABLED must not be set in production")

    def _validate_money(self) -> None:
        codes = self.currencies
        if "USD" not in codes:
            raise ValueError(
                "money.currencies must include USD, which exchange rates are quoted in"
            )
        if any(len(code) != 3 or not code.isalpha() for code in codes):
            raise ValueError("money.currencies must be three-letter ISO codes")
        if self.money_default_currency not in codes:
            raise ValueError("money.default_currency must be one of money.currencies")

    @property
    def currencies(self) -> tuple[str, ...]:
        """The currencies a purchase can be in, in the order the app shows them."""
        return tuple(c.strip().upper() for c in self.money_currencies.split(",") if c.strip())

    def may_sign_up(self, email: str) -> bool:
        """Whether this email may create an account here."""
        return not self.allowed_emails or email.lower() in self.allowed_emails

    def is_admin(self, email: str) -> bool:
        """Whether this account sees the backoffice."""
        return email.lower() in self.admin_emails

    @property
    def google_enabled(self) -> bool:
        """Whether Google sign-in has its client credentials."""
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def database_url(self) -> str:
        """SQLAlchemy async URL for asyncpg."""
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password, safe="")
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @staticmethod
    def get_settings() -> "Settings":
        """Factory method to create and return a Settings instance."""
        return Settings()

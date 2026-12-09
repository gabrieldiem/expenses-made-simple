"""Dependency injection module: module-level singletons plus `Depends` providers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, timedelta
from functools import partial
from logging import Logger

from fastapi import Depends, Security
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from clients.anthropic_client import AnthropicGateway, VertexTarget
from clients.bedrock_retention import BedrockRetentionGuard
from clients.chat_completions_client import ChatCompletionsGateway
from clients.google_oauth_client import GoogleOAuthClient
from clock import local_today, utc_now
from db.repositories.category_repository import CategoryRepository
from db.repositories.ai_settings_repository import AiSettingsRepository
from db.repositories.ai_usage_repository import AiUsageRepository
from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.session_repository import SessionRepository
from db.repositories.transaction_repository import TransactionRepository
from db.repositories.user_repository import UserRepository
from db.tables.user import User
from initializers import init_logger
from services.admin_service import AdminService
from services.ai_settings_service import AiDefaults, AiSettingsService
from services.ai_types import AiGateway
from services.catalog import provider
from services.category_service import CategoryService
from services.auth_service import AuthService, NewAccount
from services.demo_seed import DemoRepositories, DemoSeedService
from services.errors import AdminOnly
from services.export_service import ExportService
from services.google_identity import GoogleSignIn
from services.import_assistant import AssistantParts, ImportAssistant
from services.import_edits import EditorParts, ImportEditor
from services.import_jobs import ImportJobs
from services.import_reader import ImportReader, ReaderRepositories, ReaderServices
from services.import_service import ImportService
from services.merchant_service import MerchantService
from services.overview_service import OverviewService, OverviewTuning
from services.pending_imports import PendingImports
from services.payment_method_service import PaymentMethodService
from services.profile_service import ProfileService
from services.prompt_service import PromptService
from services.rate_service import RateService
from services.recurring import RecurringRule
from services.rule_service import RuleService
from services.secret_box import SecretBox
from services.session_tokens import SessionTokens
from services.transaction_service import TransactionService
from services.usage_service import UsageService
from settings import Settings

settings: Settings = Settings.get_settings()
logger: Logger = init_logger(settings)
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
)
session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)
session_tokens = SessionTokens(settings.session_secret)
secret_box = SecretBox(settings.encryption_secret)
# One gateway per provider this server can call. A new provider is a new entry here plus its
# models in resources/ai_providers.json.
# Before anything goes to a Bedrock model, Bedrock itself must say it retains nothing.
bedrock_retention = BedrockRetentionGuard(
    logger, provider("bedrock").endpoint("chat", settings.bedrock_region), utc_now
)

# Keyed "provider:api": a model's `api` picks the gateway that speaks it.
ai_gateways: dict[str, AiGateway] = {
    "anthropic:anthropic": AnthropicGateway(logger),
    "bedrock:anthropic": AnthropicGateway(
        logger,
        base_url=provider("bedrock").endpoint("anthropic", settings.bedrock_region),
        retention=bedrock_retention,
    ),
    # Kimi K2.5, an open-weight model AWS runs, over Bedrock's OpenAI-style endpoint.
    "bedrock:chat": ChatCompletionsGateway(
        logger,
        base_url=provider("bedrock").endpoint("chat", settings.bedrock_region),
        retention=bedrock_retention,
    ),
    "vertex:anthropic": AnthropicGateway(
        logger,
        vertex=VertexTarget(
            settings.vertex_project_id, settings.vertex_location, settings.google_credentials
        ),
    ),
}

# Google Cloud signs in with GOOGLE_CREDENTIALS_JSON, so this stands in for a key.
GOOGLE_CREDENTIALS = "google-application-default-credentials"
# Imports waiting to be added or discarded, in this process's memory only (pending_imports.py).
pending_imports = PendingImports(
    utc_now, timedelta(minutes=settings.imports_keep_minutes), settings.imports_max_pending
)


def today() -> date:
    """Today in the configured time zone."""
    return local_today(settings.calendar_time_zone)


def get_settings() -> Settings:
    """FastAPI dependency provider for Settings."""
    return settings


def get_engine() -> AsyncEngine:
    """FastAPI dependency provider for the database engine."""
    return engine


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Commits on success, rolls back on error."""
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


# scope="function" commits before the response goes out. With the default the commit comes after
# it: a client could read stale data right away, and a failed commit would still have said 200.
DB_SESSION = Depends(get_session, scope="function")


# --- Accounts ---


def build_auth_service(session: AsyncSession) -> AuthService:
    """AuthService wired to a session."""
    return AuthService(
        users=UserRepository(session),
        sessions=SessionRepository(session),
        tokens=session_tokens,
        session_ttl=timedelta(days=settings.session_max_age_days),
        now=utc_now,
        new_account=NewAccount(settings.money_default_currency, settings.may_sign_up),
    )


def get_auth_service(session: AsyncSession = DB_SESSION) -> AuthService:
    """FastAPI dependency provider for AuthService."""
    return build_auth_service(session)


def get_google_sign_in() -> GoogleSignIn | None:
    """The Google client; None until it has credentials."""
    if not settings.google_enabled:
        return None
    return GoogleOAuthClient(
        settings.google_client_id,
        settings.google_client_secret,
        f"{settings.public_url}/api/auth/google/callback",
        utc_now,
    )


# How a request proves its session, as the OpenAPI spec shows it. The app sends the cookie;
# Swagger's Authorize and tools like curl send the same token as a Bearer header.
_SESSION_COOKIE = APIKeyCookie(
    name=settings.session_cookie_name,
    scheme_name="session cookie",
    description="Set when you sign in. Same-origin requests send it on their own.",
    auto_error=False,
)
_SESSION_BEARER = HTTPBearer(
    scheme_name="session token",
    description=f"The value of your {settings.session_cookie_name} cookie, as a Bearer token.",
    auto_error=False,
)


def get_session_token(
    cookie: str | None = Security(_SESSION_COOKIE),
    bearer: HTTPAuthorizationCredentials | None = Security(_SESSION_BEARER),
) -> str | None:
    """The raw session token. A Bearer header wins over the cookie."""
    return bearer.credentials if bearer else cookie


async def get_current_user(
    token: str | None = Depends(get_session_token),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """The signed-in user. Raises NotAuthenticated (→ 401) without a valid session."""
    return await auth.authenticate(token)


async def get_admin_user(user: User = Depends(get_current_user)) -> User:
    """The signed-in user if they're in ADMIN_EMAILS. Anyone else gets AdminOnly (→ 404)."""
    if not settings.is_admin(user.email):
        raise AdminOnly(str(user.id))
    return user


def get_admin_service(session: AsyncSession = DB_SESSION) -> AdminService:
    """FastAPI dependency provider for AdminService."""
    return AdminService(
        (AiUsageRepository(session), UserRepository(session)), utc_now, settings.calendar_time_zone
    )


def get_profile_service(session: AsyncSession = DB_SESSION) -> ProfileService:
    """FastAPI dependency provider for ProfileService."""
    return ProfileService(UserRepository(session), settings.currencies)


def get_export_service(session: AsyncSession = DB_SESSION) -> ExportService:
    """FastAPI dependency provider for ExportService."""
    return ExportService(
        (
            TransactionRepository(session),
            MerchantRepository(session),
            PaymentMethodRepository(session),
            ExchangeRateRepository(session),
            MerchantRuleRepository(session),
            MerchantDescriptorRepository(session),
        ),
        CategoryRepository(session),
        utc_now,
    )


# --- AI ---


def ai_defaults() -> AiDefaults:
    """settings.json → ai, and the server-wide key."""
    keys = {
        "anthropic": settings.anthropic_api_key,
        "bedrock": settings.bedrock_api_key,
        "vertex": (
            GOOGLE_CREDENTIALS if settings.vertex_project_id and settings.google_credentials else ""
        ),
    }
    return AiDefaults(
        provider=settings.ai_provider,
        model=settings.ai_model or provider(settings.ai_provider).models[0].id,
        require_zdr=settings.ai_require_zdr,
        ask_below=settings.ai_ask_below,
        reading_max_tokens=settings.ai_reading_max_tokens,
        merchant_max_tokens=settings.ai_merchant_max_tokens,
        server_keys={p: key for p, key in keys.items() if key},
        server_key_has_zdr={
            "anthropic": settings.anthropic_key_has_zdr,
            "bedrock": settings.bedrock_no_data_retention,
            "vertex": settings.vertex_no_data_retention,
        },
    )


def get_ai_gateways() -> dict[str, AiGateway]:
    """The providers this server can call. Tests replace it with fakes."""
    return ai_gateways


def build_ai_settings_service(
    session: AsyncSession, gateways: dict[str, AiGateway]
) -> AiSettingsService:
    """AiSettingsService wired to a session."""
    return AiSettingsService(AiSettingsRepository(session), secret_box, ai_defaults(), gateways)


def get_ai_settings_service(
    session: AsyncSession = DB_SESSION,
    gateways: dict[str, AiGateway] = Depends(get_ai_gateways),
) -> AiSettingsService:
    """FastAPI dependency provider for AiSettingsService."""
    return build_ai_settings_service(session, gateways)


def build_prompt_service(session: AsyncSession) -> PromptService:
    """PromptService wired to a session."""
    return PromptService(
        (MerchantRepository(session), MerchantDescriptorRepository(session)),
        TransactionRepository(session),
        MerchantRuleRepository(session),
        settings.currencies,
        settings.ai_known_merchants_in_prompt,
        (CategoryService(CategoryRepository(session)), PaymentMethodRepository(session)),
    )


def get_prompt_service(session: AsyncSession = DB_SESSION) -> PromptService:
    """FastAPI dependency provider for PromptService."""
    return build_prompt_service(session)


def build_usage_service(session: AsyncSession) -> UsageService:
    """UsageService wired to a session."""
    return UsageService(
        (AiUsageRepository(session), ExchangeRateRepository(session)),
        utc_now,
        settings.calendar_time_zone,
    )


def get_usage_service(session: AsyncSession = DB_SESSION) -> UsageService:
    """FastAPI dependency provider for UsageService."""
    return build_usage_service(session)


def get_rule_service(session: AsyncSession = DB_SESSION) -> RuleService:
    """FastAPI dependency provider for RuleService."""
    return RuleService(MerchantRuleRepository(session))


# --- Money ---


def get_category_service(session: AsyncSession = DB_SESSION) -> CategoryService:
    """FastAPI dependency provider for CategoryService."""
    return CategoryService(CategoryRepository(session))


def get_payment_method_service(session: AsyncSession = DB_SESSION) -> PaymentMethodService:
    """FastAPI dependency provider for PaymentMethodService."""
    return PaymentMethodService(PaymentMethodRepository(session))


def get_rate_service(session: AsyncSession = DB_SESSION) -> RateService:
    """FastAPI dependency provider for RateService."""
    return RateService(ExchangeRateRepository(session), settings.currencies, today)


def get_transaction_service(session: AsyncSession = DB_SESSION) -> TransactionService:
    """FastAPI dependency provider for TransactionService."""
    return TransactionService(
        (
            TransactionRepository(session),
            MerchantRepository(session),
            ExchangeRateRepository(session),
        ),
        (
            PaymentMethodService(PaymentMethodRepository(session)),
            CategoryService(CategoryRepository(session)),
        ),
        settings.currencies,
        today,
    )


def get_merchant_service(session: AsyncSession = DB_SESSION) -> MerchantService:
    """FastAPI dependency provider for MerchantService."""
    return MerchantService(
        (
            MerchantRepository(session),
            MerchantDescriptorRepository(session),
            TransactionRepository(session),
            ExchangeRateRepository(session),
        ),
        CategoryService(CategoryRepository(session)),
        utc_now,
    )


def get_overview_service(session: AsyncSession = DB_SESSION) -> OverviewService:
    """FastAPI dependency provider for OverviewService."""
    return OverviewService(
        (
            TransactionRepository(session),
            ExchangeRateRepository(session),
            PaymentMethodRepository(session),
        ),
        settings.currencies,
        OverviewTuning(
            months=settings.overview_months,
            top_merchants=settings.overview_top_merchants,
            recurring=RecurringRule(
                settings.recurring_min_months,
                settings.recurring_day_tolerance,
                settings.recurring_amount_tolerance_pct,
            ),
        ),
        today,
    )


# --- Imports ---


def get_pending_imports() -> PendingImports:
    """The process's pending imports. Tests may replace it."""
    return pending_imports


def get_import_service(
    session: AsyncSession = DB_SESSION, store: PendingImports = Depends(get_pending_imports)
) -> ImportService:
    """FastAPI dependency provider for ImportService."""
    return ImportService(
        store,
        (
            MerchantRepository(session),
            MerchantDescriptorRepository(session),
            TransactionRepository(session),
        ),
        (
            PaymentMethodService(PaymentMethodRepository(session)),
            CategoryService(CategoryRepository(session)),
        ),
        (settings.ai_max_file_mb * 1024 * 1024, utc_now),
    )


def build_import_editor(session: AsyncSession) -> ImportEditor:
    """ImportEditor wired to a session."""
    return ImportEditor(
        EditorParts(
            merchants=MerchantRepository(session),
            descriptors=MerchantDescriptorRepository(session),
            transactions=TransactionRepository(session),
            payment_methods=PaymentMethodService(PaymentMethodRepository(session)),
            categories=CategoryService(CategoryRepository(session)),
            rules=RuleService(MerchantRuleRepository(session)),
        ),
        utc_now,
    )


def get_import_editor(session: AsyncSession = DB_SESSION) -> ImportEditor:
    """FastAPI dependency provider for ImportEditor."""
    return build_import_editor(session)


def build_import_reader(session: AsyncSession, gateways: dict[str, AiGateway]) -> ImportReader:
    """ImportReader wired to a session."""
    return ImportReader(
        ReaderRepositories(
            users=UserRepository(session),
            merchants=MerchantRepository(session),
            descriptors=MerchantDescriptorRepository(session),
            transactions=TransactionRepository(session),
            payment_methods=PaymentMethodRepository(session),
        ),
        ReaderServices(
            ai=build_ai_settings_service(session, gateways),
            prompts=build_prompt_service(session),
            usage=build_usage_service(session),
            categories=CategoryService(CategoryRepository(session)),
        ),
        settings.currencies,
        (utc_now, today),
    )


def build_import_assistant(
    session: AsyncSession, gateways: dict[str, AiGateway]
) -> ImportAssistant:
    """ImportAssistant wired to a session."""
    return ImportAssistant(
        AssistantParts(
            users=UserRepository(session),
            ai=build_ai_settings_service(session, gateways),
            prompts=build_prompt_service(session),
            usage=build_usage_service(session),
            logger=logger,
            now=utc_now,
        ),
        build_import_editor(session),
    )


def get_import_assistant(
    session: AsyncSession = DB_SESSION,
    gateways: dict[str, AiGateway] = Depends(get_ai_gateways),
) -> ImportAssistant:
    """FastAPI dependency provider for ImportAssistant."""
    return build_import_assistant(session, gateways)


@asynccontextmanager
async def _own_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


def get_import_jobs(gateways: dict[str, AiGateway] = Depends(get_ai_gateways)) -> ImportJobs:
    """Background reading of imports, in sessions of their own. Tests replace it."""
    return ImportJobs(
        _own_session,
        (
            partial(build_import_reader, gateways=gateways),
            partial(build_import_assistant, gateways=gateways),
        ),
        logger,
    )


# --- Operator ---


def build_demo_seed(session: AsyncSession) -> DemoSeedService:
    """The demo account seed wired to a session."""
    return DemoSeedService(
        DemoRepositories(
            users=UserRepository(session),
            methods=PaymentMethodRepository(session),
            merchants=MerchantRepository(session),
            descriptors=MerchantDescriptorRepository(session),
            transactions=TransactionRepository(session),
            rates=ExchangeRateRepository(session),
            rules=MerchantRuleRepository(session),
        ),
        today,
    )

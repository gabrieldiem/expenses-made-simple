"""A person's AI setup: provider, model per job, when to ask them, and their API key."""

from dataclasses import dataclass

from db.repositories.ai_settings_repository import AiSettingsRepository
from db.tables.ai_settings import AiSettings
from db.tables.user import User
from services.ai_types import AiCall, AiGateway
from services.catalog import provider as find_provider
from services.errors import AiNotConfigured, UnknownProvider
from services.secret_box import SecretBox, key_hint

_READING_EFFORT = "low"
_MERCHANT_EFFORT = "medium"


@dataclass(frozen=True, slots=True)
class AiDefaults:
    """settings.json → ai, plus the server-wide key (ANTHROPIC_API_KEY)."""

    provider: str
    reading_model: str
    merchant_model: str
    ask_below: int
    reading_max_tokens: int
    merchant_max_tokens: int
    server_keys: dict[str, str]


@dataclass(frozen=True, slots=True)
class AiView:
    """What Settings → AI shows. `key_source`: yours, server or none."""

    provider: str
    reading_model: str
    merchant_model: str
    ask_below: int
    key_source: str
    key_hint: str | None
    key_unreadable: bool


@dataclass(frozen=True, slots=True)
class AiSetup:
    """Everything an import needs to call the AI."""

    gateway: AiGateway
    reading: AiCall
    merchant: AiCall
    ask_below: int


@dataclass(frozen=True, slots=True)
class AiChoices:
    """A new provider, models and threshold."""

    provider: str
    reading_model: str
    merchant_model: str
    ask_below: int


class AiSettingsService:
    """Owns `ai_settings`. Keys are sealed with SecretBox and never leave the server."""

    def __init__(
        self,
        repository: AiSettingsRepository,
        box: SecretBox,
        defaults: AiDefaults,
        gateways: dict[str, AiGateway],
    ) -> None:
        self._repository = repository
        self._box = box
        self._defaults = defaults
        self._gateways = gateways

    async def _row(self, user: User) -> AiSettings:
        row = await self._repository.get(user.id)
        if row is not None:
            return row
        d = self._defaults
        return AiSettings(
            user_id=user.id,
            provider=d.provider,
            reading_model=d.reading_model,
            merchant_model=d.merchant_model,
            ask_below=d.ask_below,
            api_key_encrypted=None,
            api_key_hint=None,
        )

    def _own_key(self, row: AiSettings) -> str | None:
        return self._box.open(row.api_key_encrypted) if row.api_key_encrypted else None

    def _view(self, row: AiSettings) -> AiView:
        own = self._own_key(row)
        server = self._defaults.server_keys.get(row.provider)
        source = "yours" if own else "server" if server else "none"
        return AiView(
            provider=row.provider,
            reading_model=row.reading_model,
            merchant_model=row.merchant_model,
            ask_below=row.ask_below,
            key_source=source,
            key_hint=row.api_key_hint if own else None,
            key_unreadable=bool(row.api_key_encrypted) and own is None,
        )

    async def view(self, user: User) -> AiView:
        """Their settings, without the key."""
        return self._view(await self._row(user))

    async def ask_below(self, user: User) -> int:
        """Their confidence threshold."""
        return (await self._row(user)).ask_below

    async def choose(self, user: User, choices: AiChoices) -> AiView:
        """Change provider, models and threshold. Models are checked against the catalog."""
        offered = find_provider(choices.provider)
        offered.model(choices.reading_model)
        offered.model(choices.merchant_model)
        row = await self._row(user)
        if row.provider != choices.provider:
            row.api_key_encrypted, row.api_key_hint = None, None
        row.provider = choices.provider
        row.reading_model, row.merchant_model = choices.reading_model, choices.merchant_model
        row.ask_below = max(0, min(100, choices.ask_below))
        return self._view(await self._repository.save(row))

    async def save_key(self, user: User, api_key: str) -> AiView:
        """Seal and store their key."""
        row = await self._row(user)
        row.api_key_encrypted = self._box.seal(api_key.strip())
        row.api_key_hint = key_hint(api_key.strip())
        return self._view(await self._repository.save(row))

    async def forget_key(self, user: User) -> AiView:
        """Remove their key; the server's key, if any, takes over."""
        row = await self._row(user)
        row.api_key_encrypted, row.api_key_hint = None, None
        return self._view(await self._repository.save(row))

    async def setup(self, user: User) -> AiSetup:
        """How to call the AI for this person, or AiNotConfigured."""
        row = await self._row(user)
        api_key = self._own_key(row) or self._defaults.server_keys.get(row.provider)
        if not api_key:
            raise AiNotConfigured(str(user.id))
        gateway = self._gateways.get(row.provider)
        if gateway is None:
            raise UnknownProvider(row.provider)
        offered = find_provider(row.provider)
        d = self._defaults
        return AiSetup(
            gateway=gateway,
            reading=AiCall(
                api_key,
                row.reading_model,
                offered.model(row.reading_model).fallbacks,
                d.reading_max_tokens,
                _READING_EFFORT,
            ),
            merchant=AiCall(
                api_key,
                row.merchant_model,
                offered.model(row.merchant_model).fallbacks,
                d.merchant_max_tokens,
                _MERCHANT_EFFORT,
            ),
            ask_below=row.ask_below,
        )

    async def check(self, user: User) -> None:
        """Ask the provider whether the key works with both models."""
        setup = await self.setup(user)
        await setup.gateway.check(setup.reading)
        if setup.merchant.model != setup.reading.model:
            await setup.gateway.check(setup.merchant)

"""A person's AI setup: model, threshold, API key and Zero Data Retention. The provider isn't a
choice: the server runs one (settings ai.provider). The model is, among the ones that provider
offers in resources/ai_providers.json."""

from dataclasses import dataclass

from db.repositories.ai_settings_repository import AiSettingsRepository
from db.tables.ai_settings import AiSettings
from db.tables.user import User
from services.ai_types import AiCall, AiGateway
from services.catalog import AiModel, AiProvider
from services.catalog import provider as find_provider
from services.errors import (
    AiKeysNotUsed,
    AiNotConfigured,
    AiZdrUnconfirmed,
    UnknownModel,
    UnknownProvider,
)
from services.secret_box import SecretBox, key_hint

_READING_EFFORT = "low"
_MERCHANT_EFFORT = "medium"


@dataclass(frozen=True, slots=True)
class AiDefaults:
    """settings.json → ai, plus the server-wide key and what the operator says about it."""

    provider: str
    model: str
    require_zdr: bool
    ask_below: int
    reading_max_tokens: int
    merchant_max_tokens: int
    server_keys: dict[str, str]
    # Per provider: the operator says the server's key retains nothing (Anthropic ZDR, or
    # Bedrock's "No data retention").
    server_key_has_zdr: dict[str, bool]


@dataclass(frozen=True, slots=True)
class AiView:
    # pylint: disable=too-many-instance-attributes
    """What Settings shows. `key_source`: yours, server or none. `zdr_ok`: imports may run."""

    provider: str
    model: str
    ask_below: int
    key_source: str
    key_hint: str | None
    key_unreadable: bool
    zdr_confirmed: bool
    zdr_required: bool
    zdr_ok: bool


@dataclass(frozen=True, slots=True)
class AiSetup:
    """Everything a call needs, and whose key pays for it."""

    gateway: AiGateway
    model: AiModel
    reading: AiCall
    merchant: AiCall
    ask_below: int
    key_source: str
    # SecretBox.fingerprint of the key and its last four characters, for the backoffice.
    key_id: str = ""
    key_hint: str = ""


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
        return AiSettings(
            user_id=user.id,
            provider=self._defaults.provider,
            ask_below=self._defaults.ask_below,
            model=None,
            api_key_encrypted=None,
            api_key_hint=None,
            zdr_confirmed=False,
        )

    def _provider(self) -> AiProvider:
        return find_provider(self._defaults.provider)

    def _model(self, row: AiSettings) -> AiModel:
        """Their pick, if this server's provider offers it; otherwise the default."""
        offered = self._provider()
        for model_id in (row.model, self._defaults.model):
            if model_id:
                try:
                    return offered.model(model_id)
                except UnknownModel:
                    continue
        return offered.models[0]

    def _gateway(self, model: AiModel) -> AiGateway:
        provider = self._defaults.provider
        gateway = self._gateways.get(f"{provider}:{model.api}") or self._gateways.get(provider)
        if gateway is None:
            raise UnknownProvider(provider)
        return gateway

    def _own_key(self, row: AiSettings) -> str | None:
        """Their key, if they saved one for the provider this server runs now: an Anthropic key
        is never sent to Bedrock, nor the other way round."""
        if not row.api_key_encrypted or row.provider != self._defaults.provider:
            return None
        if not self._provider().takes_keys:
            return None
        return self._box.open(row.api_key_encrypted)

    def _source(self, row: AiSettings) -> str:
        if self._own_key(row):
            return "yours"
        return "server" if self._defaults.server_keys.get(self._defaults.provider) else "none"

    def _zdr_ok(self, row: AiSettings, source: str) -> bool:
        if not self._defaults.require_zdr:
            return True
        if source == "server":
            return self._defaults.server_key_has_zdr.get(self._defaults.provider, False)
        return bool(row.zdr_confirmed)

    def _view(self, row: AiSettings) -> AiView:
        source = self._source(row)
        return AiView(
            provider=self._defaults.provider,
            model=self._model(row).id,
            ask_below=row.ask_below,
            key_source=source,
            key_hint=row.api_key_hint if source == "yours" else None,
            key_unreadable=row.provider == self._defaults.provider
            and bool(row.api_key_encrypted)
            and self._own_key(row) is None,
            zdr_confirmed=bool(row.zdr_confirmed),
            zdr_required=self._defaults.require_zdr,
            zdr_ok=self._zdr_ok(row, source),
        )

    async def view(self, user: User) -> AiView:
        """Their settings, without the key."""
        return self._view(await self._row(user))

    async def ask_below(self, user: User) -> int:
        """Their confidence threshold."""
        return (await self._row(user)).ask_below

    async def choose(
        self,
        user: User,
        ask_below: int | None,
        zdr_confirmed: bool | None,
        model: str | None = None,
    ) -> AiView:
        """Pick a model the provider offers (else UnknownModel), change the threshold, and say
        whether their key's organization retains nothing."""
        row = await self._row(user)
        if model is not None:
            row.model = self._provider().model(model).id
        if ask_below is not None:
            row.ask_below = max(0, min(100, ask_below))
        if zdr_confirmed is not None:
            row.zdr_confirmed = zdr_confirmed
        return self._view(await self._repository.save(row))

    async def save_key(self, user: User, api_key: str) -> AiView:
        """Seal and store their key. A new key may belong to another organization, so the ZDR
        confirmation starts over."""
        if not self._provider().takes_keys:
            raise AiKeysNotUsed(self._defaults.provider)
        row = await self._row(user)
        row.provider = self._defaults.provider
        row.api_key_encrypted = self._box.seal(api_key.strip())
        row.api_key_hint = key_hint(api_key.strip())
        row.zdr_confirmed = False
        return self._view(await self._repository.save(row))

    async def forget_key(self, user: User) -> AiView:
        """Remove their key; the server's key, if any, takes over."""
        row = await self._row(user)
        row.api_key_encrypted, row.api_key_hint, row.zdr_confirmed = None, None, False
        return self._view(await self._repository.save(row))

    async def _resolve(self, user: User) -> tuple[AiSettings, str, str]:
        row = await self._row(user)
        api_key = self._own_key(row) or self._defaults.server_keys.get(self._defaults.provider)
        if not api_key:
            raise AiNotConfigured(str(user.id))
        return row, api_key, self._source(row)

    async def setup(self, user: User) -> AiSetup:
        """How to call the AI for this person: AiNotConfigured without a key, AiZdrUnconfirmed
        when the server requires Zero Data Retention and nobody vouched for it."""
        row, api_key, source = await self._resolve(user)
        if not self._zdr_ok(row, source):
            raise AiZdrUnconfirmed(str(user.id))
        model = self._model(row)
        d = self._defaults
        return AiSetup(
            gateway=self._gateway(model),
            model=model,
            reading=AiCall(api_key, model.id, d.reading_max_tokens, _READING_EFFORT),
            merchant=AiCall(api_key, model.id, d.merchant_max_tokens, _MERCHANT_EFFORT),
            ask_below=row.ask_below,
            key_source=source,
            key_id=self._box.fingerprint(api_key),
            key_hint=key_hint(api_key),
        )

    async def check(self, user: User) -> None:
        """Ask the provider whether the key works with the model. Sends no data, so it doesn't
        need ZDR."""
        row, api_key, _ = await self._resolve(user)
        model = self._model(row)
        await self._gateway(model).check(AiCall(api_key, model.id, 1, _READING_EFFORT))

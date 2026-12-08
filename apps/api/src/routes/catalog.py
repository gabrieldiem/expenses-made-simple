"""What this server offers: categories, currencies, AI providers and models."""

from fastapi import APIRouter, Depends

from dependencies import ai_defaults, get_settings
from models.catalog import (
    AiModelResponse,
    AiProviderResponse,
    CatalogResponse,
    CategoryResponse,
    PricingResponse,
)
from models.mappers import money_text
from services.catalog import AiModel, load_categories, load_providers, unsorted_category
from settings import Settings

router = APIRouter(prefix="/catalog", tags=["Catalog"])


@router.get("", response_model=CatalogResponse)
async def catalog(settings: Settings = Depends(get_settings)) -> CatalogResponse:
    """Fixed by configuration, so the web caches it for the session."""
    defaults = ai_defaults()
    return CatalogResponse(
        categories=[CategoryResponse(id=c.id, color=c.color) for c in load_categories()],
        unsorted=CategoryResponse(id=unsorted_category().id, color=unsorted_category().color),
        currencies=list(settings.currencies),
        providers=[
            AiProviderResponse(
                id=p.id,
                name=p.name,
                key_hint=p.key_hint,
                takes_keys=p.takes_keys,
                models=[_model(m) for m in p.models],
                default_model=defaults.model,
                server_key=p.id in defaults.server_keys,
                server_key_has_zdr=p.id in defaults.server_keys
                and defaults.server_key_has_zdr.get(p.id, False),
            )
            for p in load_providers()
            if p.id == settings.ai_provider
        ],
        max_file_mb=settings.ai_max_file_mb,
        require_zdr=settings.ai_require_zdr,
    )


def _model(model: AiModel) -> AiModelResponse:
    p = model.prices
    return AiModelResponse(
        id=model.id,
        label=model.label,
        vision=model.vision,
        prices=PricingResponse(
            input_per_mtok=money_text(p.input_per_mtok),
            output_per_mtok=money_text(p.output_per_mtok),
            long_context_tokens=p.long_context_tokens,
            long_input_per_mtok=money_text(p.long_input_per_mtok),
            long_output_per_mtok=money_text(p.long_output_per_mtok),
        ),
    )

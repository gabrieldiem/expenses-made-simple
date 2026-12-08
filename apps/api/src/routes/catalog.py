"""What this server offers: categories, currencies, AI providers and models."""

from fastapi import APIRouter, Depends

from dependencies import ai_defaults, get_settings
from models.catalog import (
    AiModelResponse,
    AiProviderResponse,
    CatalogResponse,
    CategoryResponse,
)
from services.catalog import load_categories, load_providers, unsorted_category
from settings import Settings

router = APIRouter(prefix="/catalog", tags=["Catalog"])


@router.get("", response_model=CatalogResponse)
async def catalog(settings: Settings = Depends(get_settings)) -> CatalogResponse:
    """Fixed by configuration, so the web caches it for the session."""
    server_keys = ai_defaults().server_keys
    return CatalogResponse(
        categories=[CategoryResponse(id=c.id, color=c.color) for c in load_categories()],
        unsorted=CategoryResponse(id=unsorted_category().id, color=unsorted_category().color),
        currencies=list(settings.currencies),
        providers=[
            AiProviderResponse(
                id=p.id,
                name=p.name,
                key_hint=p.key_hint,
                models=[AiModelResponse(id=m.id, label=m.label, tier=m.tier) for m in p.models],
                server_key=p.id in server_keys,
            )
            for p in load_providers()
        ],
        max_file_mb=settings.ai_max_file_mb,
    )

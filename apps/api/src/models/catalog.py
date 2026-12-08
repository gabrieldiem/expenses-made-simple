"""Categories, currencies and AI providers: what this server offers."""

from pydantic import BaseModel


class CategoryResponse(BaseModel):
    """A category. The web names it from its id; `color` is its chart slot (0: neutral)."""

    id: str
    color: int


class PricingResponse(BaseModel):
    """US dollars per million tokens; requests over `long_context_tokens` cost the long rates."""

    input_per_mtok: str
    output_per_mtok: str
    long_context_tokens: int
    long_input_per_mtok: str
    long_output_per_mtok: str


class AiModelResponse(BaseModel):
    """A model people can pick, and whether it reads pictures (scans, photos)."""

    id: str
    label: str
    vision: bool
    prices: PricingResponse


class AiProviderResponse(BaseModel):
    """A provider and its models."""

    id: str
    name: str
    key_hint: str
    takes_keys: bool
    models: list[AiModelResponse]
    default_model: str
    server_key: bool
    server_key_has_zdr: bool


class CatalogResponse(BaseModel):
    """Everything fixed by the server's configuration."""

    categories: list[CategoryResponse]
    unsorted: CategoryResponse
    currencies: list[str]
    providers: list[AiProviderResponse]
    max_file_mb: int
    require_zdr: bool

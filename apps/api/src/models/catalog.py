"""Categories, currencies and AI providers: what this server offers."""

from pydantic import BaseModel


class CategoryResponse(BaseModel):
    """A category. The web names it from its id; `color` is its chart slot (0: neutral)."""

    id: str
    color: int


class AiModelResponse(BaseModel):
    """A model someone can pick. `tier`: fast, balanced or capable."""

    id: str
    label: str
    tier: str


class AiProviderResponse(BaseModel):
    """A provider and its models."""

    id: str
    name: str
    key_hint: str
    models: list[AiModelResponse]
    server_key: bool


class CatalogResponse(BaseModel):
    """Everything fixed by the server's configuration."""

    categories: list[CategoryResponse]
    unsorted: CategoryResponse
    currencies: list[str]
    providers: list[AiProviderResponse]
    max_file_mb: int

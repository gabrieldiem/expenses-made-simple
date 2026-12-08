"""AI settings, prompts and rules."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class AiSettingsResponse(BaseModel):
    """Provider, models, threshold and where the key comes from (`yours`, `server`, `none`)."""

    provider: str
    reading_model: str
    merchant_model: str
    ask_below: int
    key_source: Literal["yours", "server", "none"]
    key_hint: str | None
    key_unreadable: bool


class AiChoicesRequest(BaseModel):
    """New choices."""

    provider: str
    reading_model: str
    merchant_model: str
    ask_below: int = Field(ge=0, le=100)


class AiKeyRequest(BaseModel):
    """An API key. Stored encrypted and never returned."""

    api_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=300)]


class SegmentResponse(BaseModel):
    """A piece of a prompt; `personal` when it came from the person."""

    text: str
    personal: bool


class PromptResponse(BaseModel):
    """A prompt exactly as the model gets it, and which model gets it."""

    kind: Literal["reading", "merchant"]
    model: str
    segments: list[SegmentResponse]
    characters: int


class RuleResponse(BaseModel):
    """A rule."""

    id: str
    text: str


class RuleRequest(BaseModel):
    """A new rule."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]

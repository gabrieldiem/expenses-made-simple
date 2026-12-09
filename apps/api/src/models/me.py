"""The signed-in person."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from models.common import CurrencyCode, Language

Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
RateKind = Literal["official", "mep", "card", "own"]
NumberFormat = Literal["es-AR", "en-US"]


class MeResponse(BaseModel):
    """Profile. Everything but the email and language goes into the AI prompts."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str
    language: Language
    main_currency: str
    city: str
    statement_language: str
    banks: str
    about: str
    rate_kind: RateKind
    number_format: NumberFormat
    # Whether they see the backoffice (ADMIN_EMAILS).
    is_admin: bool = False


class UpdateMeRequest(BaseModel):
    """Fields to change; leave one out to keep it."""

    display_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None
    ) = None
    language: Language | None = None
    main_currency: CurrencyCode | None = None
    city: Annotated[str, StringConstraints(max_length=80)] | None = None
    statement_language: Annotated[str, StringConstraints(max_length=40)] | None = None
    banks: Short | None = None
    about: Annotated[str, StringConstraints(max_length=1000)] | None = None
    rate_kind: RateKind | None = None
    number_format: NumberFormat | None = None


class DeleteMeRequest(BaseModel):
    """Type your email to confirm."""

    confirm_email: str

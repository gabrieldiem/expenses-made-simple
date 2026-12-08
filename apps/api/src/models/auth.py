"""Request and response models for signing in."""

from pydantic import BaseModel, EmailStr, StringConstraints
from typing_extensions import Annotated

from models.common import Language

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class DevLoginRequest(BaseModel):
    """Sign in by email alone (the demo account; never available in production)."""

    email: EmailStr
    language: Language = "en"
    display_name: DisplayName | None = None


class AuthOptionsResponse(BaseModel):
    """Which ways to sign in this server offers."""

    google: bool
    dev_login: bool

"""Cards, accounts and cash."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class PaymentMethodResponse(BaseModel):
    """One of them."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    kind: str


class NewPaymentMethodRequest(BaseModel):
    """A new one."""

    name: Name
    kind: Literal["card", "account", "cash"] = "card"


class RenamePaymentMethodRequest(BaseModel):
    """A new name."""

    name: Name

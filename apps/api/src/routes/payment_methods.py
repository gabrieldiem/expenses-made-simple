"""Cards, accounts and cash."""

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import get_current_user, get_payment_method_service
from models.errors import error_responses
from models.mappers import to_payment_method
from models.payment_methods import (
    ChangePaymentMethodRequest,
    NewPaymentMethodRequest,
    PaymentMethodResponse,
)
from routes.ids import require_id
from services.errors import PaymentMethodNotFound
from services.payment_method_service import PaymentMethodService

router = APIRouter(prefix="/payment-methods", tags=["Payment methods"])


@router.get("", response_model=list[PaymentMethodResponse], responses=error_responses(401))
async def list_methods(
    user: User = Depends(get_current_user),
    methods: PaymentMethodService = Depends(get_payment_method_service),
) -> list[PaymentMethodResponse]:
    """Yours, oldest first."""
    return [to_payment_method(m) for m in await methods.list(user)]


@router.post(
    "",
    response_model=PaymentMethodResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 409),
)
async def add_method(
    body: NewPaymentMethodRequest,
    user: User = Depends(get_current_user),
    methods: PaymentMethodService = Depends(get_payment_method_service),
) -> PaymentMethodResponse:
    """A new card, account or cash."""
    return to_payment_method(await methods.add(user, body.name, body.kind))


@router.patch(
    "/{method_id}", response_model=PaymentMethodResponse, responses=error_responses(401, 404, 409)
)
async def change_method(
    method_id: str,
    body: ChangePaymentMethodRequest,
    user: User = Depends(get_current_user),
    methods: PaymentMethodService = Depends(get_payment_method_service),
) -> PaymentMethodResponse:
    """Rename it, change its kind, or both."""
    found = require_id(method_id, PaymentMethodNotFound)
    return to_payment_method(await methods.change(user, found, body.name, body.kind))


@router.delete(
    "/{method_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def remove_method(
    method_id: str,
    user: User = Depends(get_current_user),
    methods: PaymentMethodService = Depends(get_payment_method_service),
) -> None:
    """Delete it. Its purchases stay, without a payment method."""
    await methods.remove(user, require_id(method_id, PaymentMethodNotFound))

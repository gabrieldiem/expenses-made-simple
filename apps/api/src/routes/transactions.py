"""Purchases: one month at a time (or all of them), added by hand, changed or deleted, one or
many at once."""

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import get_ai_settings_service, get_current_user, get_transaction_service, today
from models.errors import error_responses
from models.mappers import to_transaction
from models.transactions import (
    BulkChangeRequest,
    BulkDeleteRequest,
    BulkResponse,
    NewTransactionRequest,
    PatchTransactionRequest,
    TransactionListResponse,
    TransactionResponse,
)
from routes.ids import parse_id, require_id
from routes.months import month_or_current
from services.ai_settings_service import AiSettingsService
from services.errors import MerchantNotFound, PaymentMethodNotFound, TransactionNotFound
from services.transaction_service import (
    BulkChanges,
    MonthQuery,
    NewPurchase,
    PurchaseChanges,
    TransactionService,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionListResponse, responses=error_responses(401, 422))
async def list_month(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    month: str | None = None,
    currency: str | None = None,
    category: str | None = None,
    q: str = "",
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> TransactionListResponse:
    """One month of purchases, newest first; `month=all` lists every one. `value` is each one
    in `currency`."""
    query = MonthQuery(
        month=None if month == "all" else month_or_current(month, today()),
        currency=(currency or user.main_currency).upper(),
        category=category,
        text=q,
    )
    views = await transactions.month(user, query, await ai.ask_below(user))
    return TransactionListResponse(
        month=query.month,
        currency=query.currency,
        total=sum(v.value or 0 for v in views),
        items=[to_transaction(v) for v in views],
    )


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 404, 422),
)
async def add(
    body: NewTransactionRequest,
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> TransactionResponse:
    """A purchase typed in by hand. A new merchant name is remembered as confirmed."""
    purchase = NewPurchase(
        occurred_on=body.occurred_on,
        amount_minor=body.amount_minor,
        currency=body.currency,
        category=body.category,
        merchant_id=parse_id(body.merchant_id, MerchantNotFound),
        merchant_name=body.merchant_name,
        payment_method_id=parse_id(body.payment_method_id, PaymentMethodNotFound),
        note=body.note,
    )
    return to_transaction(await transactions.add(user, purchase, await ai.ask_below(user)))


@router.patch("", response_model=BulkResponse, responses=error_responses(401, 404, 422))
async def change_many(
    body: BulkChangeRequest,
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
) -> BulkResponse:
    """Set a category, a payment method (null removes it) or both on many purchases at once.
    If any id isn't one of yours, nothing changes (404)."""
    changes = BulkChanges(
        category=body.category,
        payment_method_id=parse_id(body.payment_method_id, PaymentMethodNotFound),
        clear_payment_method="payment_method_id" in body.model_fields_set
        and body.payment_method_id is None,
    )
    ids = [require_id(i, TransactionNotFound) for i in body.ids]
    return BulkResponse(count=await transactions.change_many(user, ids, changes))


@router.post("/delete", response_model=BulkResponse, responses=error_responses(401, 404, 422))
async def remove_many(
    body: BulkDeleteRequest,
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
) -> BulkResponse:
    """Delete many purchases at once. If any id isn't one of yours, nothing goes (404)."""
    ids = [require_id(i, TransactionNotFound) for i in body.ids]
    return BulkResponse(count=await transactions.remove_many(user, ids))


@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    responses=error_responses(401, 404, 422),
)
async def change(
    transaction_id: str,
    body: PatchTransactionRequest,
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> TransactionResponse:
    """Change a purchase. A category set here overrides the merchant's for this one only."""
    sent = body.model_fields_set
    changes = PurchaseChanges(
        occurred_on=body.occurred_on,
        amount_minor=body.amount_minor,
        currency=body.currency,
        category=body.category,
        payment_method_id=parse_id(body.payment_method_id, PaymentMethodNotFound),
        clear_payment_method="payment_method_id" in sent and body.payment_method_id is None,
        note=body.note,
    )
    found = require_id(transaction_id, TransactionNotFound)
    return to_transaction(await transactions.change(user, found, changes, await ai.ask_below(user)))


@router.delete(
    "/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def remove(
    transaction_id: str,
    user: User = Depends(get_current_user),
    transactions: TransactionService = Depends(get_transaction_service),
) -> None:
    """Delete a purchase."""
    await transactions.remove(user, require_id(transaction_id, TransactionNotFound))

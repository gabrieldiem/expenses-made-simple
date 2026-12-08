"""Merchant memory: the review queue, everything it knows, and confirming a merchant."""

from fastapi import APIRouter, Depends

from db.tables.user import User
from dependencies import get_ai_settings_service, get_current_user, get_merchant_service
from models.errors import error_responses
from models.mappers import to_merchant
from models.merchants import ConfirmMerchantRequest, ConfirmMerchantResponse, MemoryResponse
from routes.ids import require_id
from services.ai_settings_service import AiSettingsService
from services.errors import MerchantNotFound
from services.merchant_service import MerchantEntry, MerchantService

router = APIRouter(prefix="/merchants", tags=["Merchant memory"])


@router.get("", response_model=MemoryResponse, responses=error_responses(401))
async def memory(
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> MemoryResponse:
    """What needs your eye (least sure first) and everything memory knows (biggest first)."""
    ask_below = await ai.ask_below(user)
    entries = await merchants.memory(user, ask_below)
    review = sorted(
        (e for e in entries if e.needs_review), key=lambda e: (e.merchant.confidence, -e.total)
    )
    return MemoryResponse(
        currency=user.main_currency,
        ask_below=ask_below,
        review=[to_merchant(e) for e in review],
        known=[to_merchant(e) for e in entries if e.merchant.descriptor],
    )


@router.post(
    "/{merchant_id}/confirm",
    response_model=ConfirmMerchantResponse,
    responses=error_responses(401, 404, 422),
)
async def confirm(
    merchant_id: str,
    body: ConfirmMerchantRequest,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> ConfirmMerchantResponse:
    """Say what a merchant is. Every past and future purchase from it follows."""
    found = require_id(merchant_id, MerchantNotFound)
    merchant = await merchants.confirm(user, found, body.name, body.category)
    entries = {e.merchant.id: e for e in await merchants.memory(user, await ai.ask_below(user))}
    entry = entries.get(merchant.id) or MerchantEntry(merchant, 0, 0, "you", False)
    return ConfirmMerchantResponse(merchant=to_merchant(entry))

"""Merchant memory: the review queue, every merchant, and changing, dressing up or merging one."""

from fastapi import APIRouter, Depends, Request, Response, status

from db.tables.user import User
from dependencies import get_ai_settings_service, get_current_user, get_merchant_service
from models.errors import error_responses
from models.mappers import to_merchant
from models.merchants import (
    ConfirmMerchantRequest,
    ConfirmMerchantResponse,
    MemoryResponse,
    MergeMerchantRequest,
    PatchMerchantRequest,
)
from routes.ids import require_id
from services.ai_settings_service import AiSettingsService
from services.errors import MerchantNotFound
from services.merchant_service import MerchantChanges, MerchantEntry, MerchantService

router = APIRouter(prefix="/merchants", tags=["Merchant memory"])


async def _entry(user: User, merchant_id, merchants: MerchantService, ai: AiSettingsService):
    entries = {e.merchant.id: e for e in await merchants.memory(user, await ai.ask_below(user))}
    return entries.get(merchant_id)


@router.get("", response_model=MemoryResponse, responses=error_responses(401))
async def memory(
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> MemoryResponse:
    """What needs your eye (least sure first) and every merchant (biggest first)."""
    ask_below = await ai.ask_below(user)
    entries = await merchants.memory(user, ask_below)
    review = sorted(
        (e for e in entries if e.needs_review and e.purchases),
        key=lambda e: (e.merchant.confidence, -e.total),
    )
    return MemoryResponse(
        currency=user.main_currency,
        ask_below=ask_below,
        review=[to_merchant(e) for e in review],
        known=[to_merchant(e) for e in entries],
    )


async def _respond(user, merchant, merchants, ai) -> ConfirmMerchantResponse:
    entry = await _entry(user, merchant.id, merchants, ai) or MerchantEntry(
        merchant, 0, 0, "you", False
    )
    return ConfirmMerchantResponse(merchant=to_merchant(entry))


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
    return await _respond(user, merchant, merchants, ai)


@router.patch(
    "/{merchant_id}",
    response_model=ConfirmMerchantResponse,
    responses=error_responses(401, 404, 422),
)
async def change(
    merchant_id: str,
    body: PatchMerchantRequest,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> ConfirmMerchantResponse:
    """Rename, recategorize (both confirm it) or set its emoji (`null` removes it)."""
    changes = MerchantChanges(
        name=body.name,
        category=body.category,
        emoji=body.emoji,
        clear_emoji="emoji" in body.model_fields_set and body.emoji is None,
    )
    merchant = await merchants.change(user, require_id(merchant_id, MerchantNotFound), changes)
    return await _respond(user, merchant, merchants, ai)


@router.put(
    "/{merchant_id}/logo",
    response_model=ConfirmMerchantResponse,
    responses=error_responses(401, 404, 413, 415),
)
async def set_logo(
    merchant_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> ConfirmMerchantResponse:
    """Send a PNG, JPEG, WebP or GIF (up to 2 MB) as the body. It's cropped square, 128 px."""
    found = require_id(merchant_id, MerchantNotFound)
    merchant = await merchants.set_logo(user, found, await request.body())
    return await _respond(user, merchant, merchants, ai)


@router.delete(
    "/{merchant_id}/logo",
    response_model=ConfirmMerchantResponse,
    responses=error_responses(401, 404),
)
async def remove_logo(
    merchant_id: str,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> ConfirmMerchantResponse:
    """Back to the emoji or the initial."""
    merchant = await merchants.remove_logo(user, require_id(merchant_id, MerchantNotFound))
    return await _respond(user, merchant, merchants, ai)


@router.get(
    "/{merchant_id}/logo",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}, **error_responses(401, 404)},
)
async def logo(
    merchant_id: str,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
) -> Response:
    """The logo. Ask with ?v={logo_version}: each version is cached for a year."""
    data = await merchants.logo(user, require_id(merchant_id, MerchantNotFound))
    return Response(
        data,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.post(
    "/{merchant_id}/merge",
    response_model=ConfirmMerchantResponse,
    status_code=status.HTTP_200_OK,
    responses=error_responses(401, 404, 422),
)
async def merge(
    merchant_id: str,
    body: MergeMerchantRequest,
    user: User = Depends(get_current_user),
    merchants: MerchantService = Depends(get_merchant_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> ConfirmMerchantResponse:
    """This merchant becomes part of another: its descriptors and purchases move there."""
    source = require_id(merchant_id, MerchantNotFound)
    target = require_id(body.into, MerchantNotFound)
    merchant = await merchants.merge(user, source, target)
    return await _respond(user, merchant, merchants, ai)

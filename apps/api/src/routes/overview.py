"""The overview: every number the charts show, computed here."""

from fastapi import APIRouter, Depends

from db.tables.user import User
from dependencies import get_ai_settings_service, get_current_user, get_overview_service, today
from models.errors import error_responses
from models.overview import OverviewResponse
from routes.months import month_or_current
from services.ai_settings_service import AiSettingsService
from services.overview_service import OverviewService

router = APIRouter(prefix="/overview", tags=["Overview"])


@router.get("", response_model=OverviewResponse, responses=error_responses(401, 422))
async def overview(
    month: str | None = None,
    currency: str | None = None,
    user: User = Depends(get_current_user),
    overviews: OverviewService = Depends(get_overview_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> OverviewResponse:
    """One month (YYYY-MM, default this one) in one currency (default your main one)."""
    result = await overviews.overview(
        user,
        month_or_current(month, today()),
        (currency or user.main_currency).upper(),
        await ai.ask_below(user),
    )
    return OverviewResponse.model_validate(result)

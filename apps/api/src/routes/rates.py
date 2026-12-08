"""Exchange rates: units of a currency per US dollar, by month."""

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import get_current_user, get_rate_service
from models.common import MonthText
from models.errors import error_responses
from models.rates import PutRateRequest, RateResponse
from services.errors import InvalidMonth
from services.money import parse_month
from services.rate_service import RateService

router = APIRouter(prefix="/rates", tags=["Exchange rates"])


@router.get("", response_model=list[RateResponse], responses=error_responses(401))
async def list_rates(
    user: User = Depends(get_current_user), rates: RateService = Depends(get_rate_service)
) -> list[RateResponse]:
    """Every rate you set, oldest month first."""
    return [
        RateResponse(month=r.month, currency=r.currency, per_usd=r.per_usd)
        for r in await rates.list(user)
    ]


@router.put(
    "/{month}/{currency}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 422),
)
async def put_rate(
    month: MonthText,
    currency: str,
    body: PutRateRequest,
    user: User = Depends(get_current_user),
    rates: RateService = Depends(get_rate_service),
) -> None:
    """Set a month's rate. Totals for that month convert with it from now on."""
    try:
        parsed = parse_month(month)
    except ValueError as error:
        raise InvalidMonth(month) from error
    await rates.put(user, parsed, currency.upper(), body.per_usd)

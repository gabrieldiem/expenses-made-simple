"""The backoffice. Every route answers 404 to anyone not in ADMIN_EMAILS."""

from fastapi import APIRouter, Depends

from dependencies import get_admin_service, get_admin_user
from models.admin import (
    AdminCallResponse,
    AdminMonthResponse,
    AdminUsageResponse,
    SpenderResponse,
)
from models.errors import error_responses
from models.mappers import money_text, to_totals
from services.admin_service import AdminMonth, AdminService, RecentCall, Spender

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(get_admin_user)], include_in_schema=False
)


def _spender(spender: Spender) -> SpenderResponse:
    return SpenderResponse(
        id=spender.id,
        label=spender.label,
        source=spender.source,
        people=len(spender.users),
        totals=to_totals(spender.totals),
        this_month=to_totals(spender.this_month),
        last_call=spender.last_call,
    )


def _month(month: AdminMonth) -> AdminMonthResponse:
    return AdminMonthResponse(
        month=month.month,
        totals=to_totals(month.totals),
        by_job={job: to_totals(t) for job, t in month.by_job.items()},
    )


def _call(call: RecentCall) -> AdminCallResponse:
    row = call.row
    return AdminCallResponse(
        at=row.created_at,
        email=call.email,
        model=row.model,
        job=row.job,
        key_source=row.key_source,
        key_hint=row.key_hint,
        input_tokens=row.input_tokens,
        output_tokens=row.output_tokens,
        cost_usd=money_text(row.cost_usd),
    )


@router.get("/usage", response_model=AdminUsageResponse, responses=error_responses(401, 404))
async def usage(admin: AdminService = Depends(get_admin_service)) -> AdminUsageResponse:
    """What the AI cost the whole server: by month, person, key, model and job, and the latest
    calls."""
    found = await admin.usage()
    return AdminUsageResponse(
        accounts=found.accounts,
        this_month=to_totals(found.this_month),
        all_time=to_totals(found.all_time),
        months=[_month(m) for m in found.months],
        by_job={job: to_totals(t) for job, t in found.by_job.items()},
        by_model={model: to_totals(t) for model, t in found.by_model.items()},
        people=[_spender(s) for s in found.people],
        keys=[_spender(s) for s in found.keys],
        recent=[_call(c) for c in found.recent],
    )

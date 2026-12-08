"""AI settings: provider, models, key, the rules people teach it, and the exact prompts."""

from typing import Literal

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import (
    get_ai_settings_service,
    get_current_user,
    get_prompt_service,
    get_rule_service,
    get_usage_service,
    settings,
)
from models.ai import (
    AiChoicesRequest,
    AiKeyRequest,
    AiSettingsResponse,
    PromptResponse,
    RuleRequest,
    RuleResponse,
    SegmentResponse,
    UsageMonthResponse,
    UsageResponse,
)
from models.errors import error_responses
from models.mappers import money_text, to_rule, to_totals
from routes.ids import require_id
from services.ai_settings_service import AiSettingsService, AiView
from services.catalog import provider as find_provider
from services.errors import RuleNotFound
from services.prompt_service import PromptService
from services.prompts import assistant_prompt, render
from services.rule_service import RuleService
from services.usage_service import UsageService

router = APIRouter(prefix="/ai", tags=["AI"])


def _settings(view: AiView) -> AiSettingsResponse:
    return AiSettingsResponse(
        provider=view.provider,
        model=view.model,
        ask_below=view.ask_below,
        key_source=view.key_source,  # type: ignore[arg-type]
        key_hint=view.key_hint,
        key_unreadable=view.key_unreadable,
        zdr_confirmed=view.zdr_confirmed,
        zdr_required=view.zdr_required,
        zdr_ok=view.zdr_ok,
    )


@router.get("", response_model=AiSettingsResponse, responses=error_responses(401))
async def get_settings_view(
    user: User = Depends(get_current_user), ai: AiSettingsService = Depends(get_ai_settings_service)
) -> AiSettingsResponse:
    """Your threshold, the model every call uses, where the key comes from (never the key) and
    Zero Data Retention."""
    return _settings(await ai.view(user))


@router.put("", response_model=AiSettingsResponse, responses=error_responses(401, 422))
async def choose(
    body: AiChoicesRequest,
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> AiSettingsResponse:
    """Pick a model the server's provider offers, set when to ask you, and say whether your
    key's organization retains nothing."""
    return _settings(await ai.choose(user, body.ask_below, body.zdr_confirmed, body.model))


@router.put("/key", response_model=AiSettingsResponse, responses=error_responses(401, 422))
async def save_key(
    body: AiKeyRequest,
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> AiSettingsResponse:
    """Save your API key, encrypted. It's never sent back. A new key needs ZDR confirmed again."""
    return _settings(await ai.save_key(user, body.api_key))


@router.delete("/key", response_model=AiSettingsResponse, responses=error_responses(401))
async def forget_key(
    user: User = Depends(get_current_user), ai: AiSettingsService = Depends(get_ai_settings_service)
) -> AiSettingsResponse:
    """Remove your key."""
    return _settings(await ai.forget_key(user))


@router.post(
    "/check",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 409, 422, 429, 503),
)
async def check(
    user: User = Depends(get_current_user), ai: AiSettingsService = Depends(get_ai_settings_service)
) -> None:
    """Ask the provider whether the key works with the model. No data sent, no tokens spent."""
    await ai.check(user)


@router.get("/prompts/{kind}", response_model=PromptResponse, responses=error_responses(401))
async def prompt(
    kind: Literal["reading", "merchant", "assistant"],
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
    prompts: PromptService = Depends(get_prompt_service),
) -> PromptResponse:
    """A prompt exactly as the model gets it, with the parts that came from you marked."""
    view = await ai.view(user)
    model = view.model
    if kind == "reading":
        segments = prompts.reading(user)
    elif kind == "merchant":
        segments = await prompts.merchant(user, view.ask_below)
    else:
        segments = assistant_prompt(await prompts.assistant(user, view.ask_below))
    return PromptResponse(
        kind=kind,
        model=model,
        segments=[SegmentResponse(text=s.text, personal=s.personal) for s in segments],
        characters=len(render(segments)),
    )


@router.get("/rules", response_model=list[RuleResponse], responses=error_responses(401))
async def list_rules(
    user: User = Depends(get_current_user), rules: RuleService = Depends(get_rule_service)
) -> list[RuleResponse]:
    """Your rules, in the order you wrote them."""
    return [to_rule(r) for r in await rules.list(user)]


@router.post(
    "/rules",
    response_model=RuleResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 409),
)
async def add_rule(
    body: RuleRequest,
    user: User = Depends(get_current_user),
    rules: RuleService = Depends(get_rule_service),
) -> RuleResponse:
    """A sentence the merchant prompt will carry word for word."""
    return to_rule(await rules.add(user, body.text))


@router.delete(
    "/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def remove_rule(
    rule_id: str,
    user: User = Depends(get_current_user),
    rules: RuleService = Depends(get_rule_service),
) -> None:
    """Delete a rule."""
    await rules.remove(user, require_id(rule_id, RuleNotFound))


@router.get("/usage", response_model=UsageResponse, responses=error_responses(401))
async def usage(
    user: User = Depends(get_current_user),
    usages: UsageService = Depends(get_usage_service),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> UsageResponse:
    """What the AI cost you: tokens and US dollars, this month, all time and by month. The
    prices shown are your model's."""
    model = find_provider(settings.ai_provider).model((await ai.view(user)).model)
    summary = await usages.summary(user, model)
    return UsageResponse(
        model=model.id,
        model_label=model.label,
        input_per_mtok=money_text(model.prices.input_per_mtok),
        output_per_mtok=money_text(model.prices.output_per_mtok),
        this_month=to_totals(summary.this_month),
        all_time=to_totals(summary.all_time),
        by_job={job: to_totals(t) for job, t in summary.by_job.items()},
        by_key={key: to_totals(t) for key, t in summary.by_key.items()},
        months=[
            UsageMonthResponse(month=m.month, totals=to_totals(m.totals)) for m in summary.months
        ],
        main_currency=summary.main_currency,
        this_month_main=summary.this_month_main,
        all_time_main=summary.all_time_main,
    )

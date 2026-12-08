"""AI settings: provider, models, key, the rules people teach it, and the exact prompts."""

from typing import Literal

from fastapi import APIRouter, Depends, status

from db.tables.user import User
from dependencies import (
    get_ai_settings_service,
    get_current_user,
    get_prompt_service,
    get_rule_service,
)
from models.ai import (
    AiChoicesRequest,
    AiKeyRequest,
    AiSettingsResponse,
    PromptResponse,
    RuleRequest,
    RuleResponse,
    SegmentResponse,
)
from models.errors import error_responses
from models.mappers import to_rule
from routes.ids import require_id
from services.ai_settings_service import AiChoices, AiSettingsService, AiView
from services.errors import RuleNotFound
from services.prompt_service import PromptService
from services.prompts import render
from services.rule_service import RuleService

router = APIRouter(prefix="/ai", tags=["AI"])


def _settings(view: AiView) -> AiSettingsResponse:
    return AiSettingsResponse(
        provider=view.provider,
        reading_model=view.reading_model,
        merchant_model=view.merchant_model,
        ask_below=view.ask_below,
        key_source=view.key_source,  # type: ignore[arg-type]
        key_hint=view.key_hint,
        key_unreadable=view.key_unreadable,
    )


@router.get("", response_model=AiSettingsResponse, responses=error_responses(401))
async def get_settings_view(
    user: User = Depends(get_current_user), ai: AiSettingsService = Depends(get_ai_settings_service)
) -> AiSettingsResponse:
    """Your provider, models, threshold, and where the key comes from (never the key)."""
    return _settings(await ai.view(user))


@router.put("", response_model=AiSettingsResponse, responses=error_responses(401, 422))
async def choose(
    body: AiChoicesRequest,
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> AiSettingsResponse:
    """Pick provider, models and when to ask you. Switching provider forgets your key."""
    choices = AiChoices(body.provider, body.reading_model, body.merchant_model, body.ask_below)
    return _settings(await ai.choose(user, choices))


@router.put("/key", response_model=AiSettingsResponse, responses=error_responses(401, 422))
async def save_key(
    body: AiKeyRequest,
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
) -> AiSettingsResponse:
    """Save your API key, encrypted. It's never sent back."""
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
    """Ask the provider whether the key works with your models. No tokens are spent."""
    await ai.check(user)


@router.get("/prompts/{kind}", response_model=PromptResponse, responses=error_responses(401))
async def prompt(
    kind: Literal["reading", "merchant"],
    user: User = Depends(get_current_user),
    ai: AiSettingsService = Depends(get_ai_settings_service),
    prompts: PromptService = Depends(get_prompt_service),
) -> PromptResponse:
    """A prompt exactly as the model gets it, with the parts that came from you marked."""
    view = await ai.view(user)
    if kind == "reading":
        segments, model = prompts.reading(user), view.reading_model
    else:
        segments, model = await prompts.merchant(user, view.ask_below), view.merchant_model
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

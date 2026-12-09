"""The signed-in person: profile, download my data, delete the account."""

from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse

from db.tables.user import User
from dependencies import (
    get_current_user,
    get_export_service,
    get_profile_service,
    get_settings,
    get_pending_imports,
)
from models.errors import error_responses
from models.mappers import to_me
from models.me import DeleteMeRequest, MeResponse, UpdateMeRequest
from routes.session_cookie import clear_session_cookie
from services.export_service import ExportService
from services.profile_service import ProfileChanges, ProfileService
from services.pending_imports import PendingImports
from settings import Settings

router = APIRouter(prefix="/me", tags=["Me"])


@router.get("", response_model=MeResponse, responses=error_responses(401))
async def get_me(
    user: User = Depends(get_current_user), settings: Settings = Depends(get_settings)
) -> MeResponse:
    """Who is signed in, and whether they see the backoffice."""
    return to_me(user, settings.is_admin(user.email))


@router.patch("", response_model=MeResponse, responses=error_responses(401, 422))
async def update_me(
    body: UpdateMeRequest,
    user: User = Depends(get_current_user),
    profiles: ProfileService = Depends(get_profile_service),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    """Change the profile. Everything but the language feeds the AI prompts."""
    changes = ProfileChanges(**body.model_dump(exclude_unset=True))
    updated = await profiles.update(user, changes)
    return to_me(updated, settings.is_admin(updated.email))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 422))
async def delete_me(
    body: DeleteMeRequest,
    response: Response,
    user: User = Depends(get_current_user),
    profiles: ProfileService = Depends(get_profile_service),
    settings: Settings = Depends(get_settings),
    pending_imports: PendingImports = Depends(get_pending_imports),
) -> None:
    """Delete the account and everything in it. Type your email to confirm."""
    user_id = user.id
    await profiles.delete(user, body.confirm_email)
    pending_imports.forget_user(user_id)
    clear_session_cookie(response, settings)


@router.get("/export", responses=error_responses(401))
async def export(
    format: Literal["json", "csv"] = "json",  # pylint: disable=redefined-builtin
    user: User = Depends(get_current_user),
    exports: ExportService = Depends(get_export_service),
) -> Response:
    """Everything as JSON (`format`, `version` inside), or the purchases as CSV."""
    if format == "csv":
        return Response(
            await exports.as_csv(user),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="expenses.csv"'},
        )
    return JSONResponse(
        await exports.as_json(user),
        headers={"Content-Disposition": 'attachment; filename="expenses.json"'},
    )

"""Statement imports: upload a PDF or picture, watch it being read, then add or discard it."""

from urllib.parse import unquote

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, status

from db.tables.user import User
from dependencies import get_current_user, get_import_jobs, get_import_service
from models.errors import error_responses
from models.imports import (
    AddImportRequest,
    AddImportResponse,
    ImportResponse,
    ImportSummaryResponse,
)
from models.mappers import to_import, to_import_summary
from routes.ids import parse_id, require_id
from services.errors import ImportNotFound, PaymentMethodNotFound
from services.import_jobs import ImportJobs
from services.import_service import AddChoices, ImportService, Upload

router = APIRouter(prefix="/imports", tags=["Imports"])


@router.post(
    "",
    response_model=ImportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 413, 415),
)
async def upload(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    request: Request,
    background: BackgroundTasks,
    content_type: str = Header(default=""),
    x_file_name: str = Header(default="statement"),
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    jobs: ImportJobs = Depends(get_import_jobs),
) -> ImportResponse:
    """Send the file as the body, its type as Content-Type and its name, URL-encoded, in
    X-File-Name. Reading
    starts after this answers: poll GET /imports/{id} until `ready` or `failed`."""
    data = await request.body()
    item = await imports.start(user, Upload(unquote(x_file_name), content_type, data))
    background.add_task(jobs.read, item.id)
    return to_import(item)


@router.get("", response_model=list[ImportSummaryResponse], responses=error_responses(401))
async def recent(
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> list[ImportSummaryResponse]:
    """Your latest imports."""
    return [to_import_summary(i) for i in await imports.recent(user)]


@router.get("/{import_id}", response_model=ImportResponse, responses=error_responses(401, 404))
async def get_import(
    import_id: str,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> ImportResponse:
    """One import, with what the model wrote and every matched row."""
    return to_import(await imports.get(user, require_id(import_id, ImportNotFound)))


@router.post(
    "/{import_id}/add",
    response_model=AddImportResponse,
    responses=error_responses(401, 404, 409),
)
async def add(
    import_id: str,
    body: AddImportRequest,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> AddImportResponse:
    """Add the rows to your spending, except skipped ones and purchases already recorded."""
    choices = AddChoices(
        skip=frozenset(body.skip),
        payment_method_id=parse_id(body.payment_method_id, PaymentMethodNotFound),
    )
    added = await imports.add(user, require_id(import_id, ImportNotFound), choices)
    return AddImportResponse(added=added)


@router.delete(
    "/{import_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def discard(
    import_id: str,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> None:
    """Forget an import. Purchases it already added stay."""
    await imports.discard(user, require_id(import_id, ImportNotFound))

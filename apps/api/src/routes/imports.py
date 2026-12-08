"""Statement imports: upload a statement, watch it being read, then add or discard it.

Nothing here is stored: the upload is read in memory and dropped; the import itself lives in the
server's memory until it's added, discarded or forgotten (settings imports.keep_minutes).
"""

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
from services.import_service import AddChoices, ImportService
from services.statement_files import StatementFile

router = APIRouter(prefix="/imports", tags=["Imports"])


@router.post(
    "",
    response_model=ImportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 413, 415, 429),
)
async def upload(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    request: Request,
    background: BackgroundTasks,
    content_type: str = Header(default=""),
    x_file_name: str = Header(default="statement"),
    x_file_password: str = Header(default=""),
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    jobs: ImportJobs = Depends(get_import_jobs),
) -> ImportResponse:
    """Send the file as the body, its type as Content-Type, its name URL-encoded in
    X-File-Name and, for a protected PDF, its password URL-encoded in X-File-Password. Reading
    starts after this answers: poll GET /imports/{id} until `ready` or `failed`."""
    upload_file = StatementFile(
        file_name=unquote(x_file_name),
        media_type=content_type,
        data=await request.body(),
        password=unquote(x_file_password),
    )
    item = imports.start(user, upload_file)
    background.add_task(jobs.read, item, upload_file)
    return to_import(item)


@router.get("", response_model=list[ImportSummaryResponse], responses=error_responses(401))
async def recent(
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> list[ImportSummaryResponse]:
    """Your imports this server still remembers (it forgets them within the hour)."""
    return [to_import_summary(i) for i in imports.recent(user)]


@router.get("/{import_id}", response_model=ImportResponse, responses=error_responses(401, 404))
async def get_import(
    import_id: str,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> ImportResponse:
    """One import, with what the model wrote and every matched row."""
    return to_import(imports.get(user, require_id(import_id, ImportNotFound)))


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
    """Add the rows to your spending, except skipped ones and purchases already recorded.
    What was read is forgotten right after."""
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
    """Forget an import now. Purchases it already added stay."""
    imports.discard(user, require_id(import_id, ImportNotFound))

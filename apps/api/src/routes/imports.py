"""Statement imports: upload a statement, watch it being read, then add or discard it.

Nothing here is stored: the upload is read in memory and dropped; the import itself lives in the
server's memory until it's added, discarded or forgotten (settings imports.keep_minutes).
"""

from urllib.parse import unquote

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, status

from db.tables.user import User
from dependencies import (
    get_current_user,
    get_import_editor,
    get_import_jobs,
    get_import_service,
    get_import_assistant,
)
from models.errors import error_responses
from models.imports import (
    AddImportRequest,
    ApplyProposalRequest,
    AssistantMessageRequest,
    AddImportResponse,
    ImportResponse,
    ImportSummaryResponse,
    InferenceResponse,
    PaymentMethodChoiceRequest,
    RowChangesRequest,
)
from models.mappers import to_import, to_import_summary, to_inference
from routes.ids import parse_id, require_id
from services.errors import ImportNotFound, PaymentMethodNotFound
from services.import_assistant import ImportAssistant
from services.import_edits import ImportEditor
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
    x_read_note: str = Header(default=""),
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    jobs: ImportJobs = Depends(get_import_jobs),
) -> ImportResponse:
    """Send the file as the body, its type as Content-Type, its name URL-encoded in
    X-File-Name and, for a protected PDF, its password URL-encoded in X-File-Password. To read
    a file again with something the model should know, send that URL-encoded in X-Read-Note: it
    goes into the reading prompt for this one reading. Reading starts after this answers: poll
    GET /imports/{id} until `ready` or `failed`."""
    upload_file = StatementFile(
        file_name=unquote(x_file_name),
        media_type=content_type,
        data=await request.body(),
        password=unquote(x_file_password),
    )
    item = imports.start(user, upload_file)
    background.add_task(jobs.read, item, upload_file, unquote(x_read_note).strip()[:500])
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


@router.get(
    "/{import_id}/inferences",
    response_model=list[InferenceResponse],
    responses=error_responses(401, 404),
)
async def inferences(
    import_id: str,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
) -> list[InferenceResponse]:
    """The nerd view: every AI call made for this import, oldest first, with the request as
    sent (files left out) and the model's raw answer. It goes when the import is added or
    discarded."""
    item = imports.get(user, require_id(import_id, ImportNotFound))
    return [to_inference(i) for i in item.inferences]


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
        categories=dict(body.categories),
    )
    result = await imports.add(user, require_id(import_id, ImportNotFound), choices)
    return AddImportResponse(added=result.added, already=result.already)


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


@router.post(
    "/{import_id}/assistant",
    response_model=ImportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 404, 409, 422),
)
async def ask_assistant(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    import_id: str,
    body: AssistantMessageRequest,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    jobs: ImportJobs = Depends(get_import_jobs),
) -> ImportResponse:
    """Tell the assistant what you want changed, or answer its question; an empty message asks
    it to take a fresh look. It answers in the background with a proposal (changes to approve,
    questions to answer): poll GET /imports/{id} until `assistant.busy` is false. It proposes,
    it never changes anything; POST .../assistant/proposals/{id} applies what you approve."""
    item = imports.ask_assistant(user, require_id(import_id, ImportNotFound), body.message)
    background.add_task(jobs.assist, item)
    return to_import(item)


@router.post(
    "/{import_id}/assistant/proposals/{proposal_id}",
    response_model=ImportResponse,
    responses=error_responses(401, 404, 409),
)
async def apply_proposal(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    import_id: str,
    proposal_id: str,
    body: ApplyProposalRequest,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    assistant: ImportAssistant = Depends(get_import_assistant),
) -> ImportResponse:
    """Carry out the proposed actions you kept, by id; the others are skipped, and none at all
    dismisses the proposal. What they teach is stored right away: a merchant for a descriptor,
    a new category or card, a rule."""
    item = imports.editable(user, require_id(import_id, ImportNotFound))
    await assistant.apply(user, item, proposal_id, body.actions)
    return to_import(item)


@router.patch(
    "/{import_id}/rows/{index}",
    response_model=ImportResponse,
    responses=error_responses(401, 404, 409, 422),
)
async def change_row(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    import_id: str,
    index: int,
    body: RowChangesRequest,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    editor: ImportEditor = Depends(get_import_editor),
) -> ImportResponse:
    """Change one line before adding: its category, which merchant it is, whether it goes in,
    or its note. Naming the merchant teaches merchant memory at once: the line's descriptor
    names that merchant from now on, and past purchases read from it follow."""
    item = imports.editable(user, require_id(import_id, ImportNotFound))
    if body.category is not None:
        await editor.set_category(user, item, [index], body.category)
    if body.merchant_name is not None:
        await editor.set_merchant(user, item, [index], body.merchant_name)
    if body.included is not None:
        editor.set_included(item, [index], body.included)
    if body.note is not None:
        editor.set_note(item, [index], body.note)
    return to_import(item)


@router.put(
    "/{import_id}/payment-method",
    response_model=ImportResponse,
    responses=error_responses(401, 404, 409),
)
async def choose_payment_method(
    import_id: str,
    body: PaymentMethodChoiceRequest,
    user: User = Depends(get_current_user),
    imports: ImportService = Depends(get_import_service),
    editor: ImportEditor = Depends(get_import_editor),
) -> ImportResponse:
    """What paid for this import's purchases (null for nothing). It starts as the card whose
    last four digits match the statement's, when exactly one does."""
    item = imports.editable(user, require_id(import_id, ImportNotFound))
    method = parse_id(body.payment_method_id, PaymentMethodNotFound)
    await editor.set_payment_method(user, item, method)
    return to_import(item)

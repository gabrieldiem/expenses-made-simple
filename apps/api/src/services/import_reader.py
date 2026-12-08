"""Read an uploaded statement and match every purchase: what runs after the upload answers."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from logging import Logger

from db.repositories.merchant_repository import MerchantRepository
from db.repositories.statement_import_repository import StatementImportRepository
from db.repositories.transaction_repository import TransactionRepository
from db.repositories.user_repository import UserRepository
from db.tables.statement_import import StatementImport
from db.tables.user import User
from services.ai_settings_service import AiSettingsService, AiSetup
from services.ai_types import Document, MerchantGuess
from services.catalog import UNSORTED, category_ids
from services.descriptor import descriptor_key
from services.errors import DomainError, StatementUnreadable
from services.import_types import ImportRow
from services.markdown_table import ParsedRow, parse_table
from services.merchant_matcher import MerchantMatcher
from services.prompt_service import PromptService
from services.prompts import render

# Below this, the AI couldn't tell: the merchant is filed as Unsorted until the person says.
UNKNOWN_BELOW = 40
_GUESS_BATCH = 60

FAILURE_CODES: dict[str, str] = {
    "AiNotConfigured": "ai_not_configured",
    "AiKeyRejected": "ai_key_rejected",
    "AiBusy": "ai_busy",
    "AiUnavailable": "ai_unavailable",
    "AiRefused": "ai_refused",
    "AiRequestRejected": "ai_request_rejected",
    "StatementUnreadable": "statement_unreadable",
    "UnknownProvider": "ai_not_configured",
    "UnknownModel": "ai_not_configured",
}


@dataclass(frozen=True, slots=True)
class ReaderRepositories:
    """What reading an import touches."""

    imports: StatementImportRepository
    users: UserRepository
    merchants: MerchantRepository
    transactions: TransactionRepository


class ImportReader:
    """Turns an import in `reading` into one that's `ready` (or `failed`)."""

    def __init__(
        self,
        repositories: ReaderRepositories,
        ai: AiSettingsService,
        prompts: PromptService,
        currencies: tuple[str, ...],
        now: Callable[[], datetime],
        logger: Logger,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._repos = repositories
        self._ai = ai
        self._prompts = prompts
        self._currencies = currencies
        self._now = now
        self._logger = logger

    async def process(self, import_id) -> None:
        """Read and match. Failures end in `failed` with a code, never in an exception."""
        item = await self._repos.imports.get_with_file(import_id)
        if item is None or item.status != "reading":
            return
        user = await self._repos.users.get(item.user_id)
        if user is None:
            return
        try:
            await self._read_and_match(item, user)
        except DomainError as error:
            self._fail(item, FAILURE_CODES.get(type(error).__name__, "unexpected"))
            self._logger.info("Import %s failed: %s", item.id, type(error).__name__)
        await self._repos.imports.save(item)

    def _fail(self, item: StatementImport, code: str) -> None:
        item.status, item.error_code = "failed", code
        item.file, item.finished_at = None, self._now()

    async def _read_and_match(self, item: StatementImport, user: User) -> None:
        setup = await self._ai.setup(user)
        item.reading_model = setup.reading.model
        system = render(self._prompts.reading(user))
        document = Document(item.file or b"", item.media_type)
        item.markdown = await setup.gateway.read_statement(setup.reading, document, system)
        item.status = "matching"
        await self._repos.imports.save(item)
        table = parse_table(item.markdown, self._now().date(), user.main_currency, self._currencies)
        if not table.rows:
            raise StatementUnreadable(f"{len(table.skipped)} rows, none usable")
        rows = await self._match(user, list(table.rows), setup)
        item.rows = [row.to_json() for row in rows]
        item.status, item.file, item.finished_at = "ready", None, self._now()

    async def _match(self, user: User, parsed: list[ParsedRow], setup: AiSetup) -> list[ImportRow]:
        matcher = MerchantMatcher(await self._repos.merchants.list_for(user.id))
        unknown = sorted(
            {
                descriptor_key(r.descriptor): r.descriptor
                for r in parsed
                if not matcher.find(r.descriptor)
            }.values()
        )
        guesses = await self._guess(user, unknown, setup)
        rows = []
        for index, row in enumerate(parsed):
            found = matcher.find(row.descriptor)
            if found is not None:
                rows.append(await self._known_row(user, index, row, found.merchant, found.how))
            else:
                rows.append(_guessed_row(index, row, guesses.get(descriptor_key(row.descriptor))))
        return rows

    async def _known_row(
        self, user: User, index: int, row: ParsedRow, merchant, how: str
    ) -> ImportRow:
        duplicate = await self._repos.transactions.exists(
            user.id, merchant.id, row.occurred_on, row.amount_minor, row.currency
        )
        return ImportRow(
            index=index,
            line=row.line,
            occurred_on=row.occurred_on.isoformat(),
            descriptor=row.descriptor,
            currency=row.currency,
            amount_minor=row.amount_minor,
            match="duplicate" if duplicate else how,
            merchant_id=str(merchant.id),
            name=merchant.name,
            category=UNSORTED if merchant.status == "unknown" else merchant.category,
            confidence=merchant.confidence,
            reason=merchant.reason,
        )

    async def _guess(
        self, user: User, descriptors: list[str], setup: AiSetup
    ) -> dict[str, MerchantGuess]:
        if not descriptors:
            return {}
        system = render(await self._prompts.merchant(user, setup.ask_below))
        found: dict[str, MerchantGuess] = {}
        for start in range(0, len(descriptors), _GUESS_BATCH):
            batch = descriptors[start : start + _GUESS_BATCH]
            for guess in await setup.gateway.guess_merchants(
                setup.merchant, system, batch, list(category_ids())
            ):
                found[descriptor_key(guess.descriptor)] = guess
        return found


def _guessed_row(index: int, row: ParsedRow, guess: MerchantGuess | None) -> ImportRow:
    """A row whose merchant memory doesn't know: the AI's guess, or nothing."""
    confidence = max(0, min(100, guess.confidence)) if guess else 0
    valid = guess is not None and guess.category in category_ids()
    known = valid and confidence >= UNKNOWN_BELOW
    return ImportRow(
        index=index,
        line=row.line,
        occurred_on=row.occurred_on.isoformat(),
        descriptor=row.descriptor,
        currency=row.currency,
        amount_minor=row.amount_minor,
        match="ai" if known else "unknown",
        merchant_id=None,
        name=(
            guess.merchant.strip()[:80] if guess and guess.merchant.strip() else row.descriptor[:80]
        ),
        category=guess.category if known and guess else UNSORTED,
        confidence=confidence if valid else 0,
        reason=(guess.reason.strip()[:400] if guess else ""),
    )

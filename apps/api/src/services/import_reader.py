"""Read an uploaded statement and match every purchase: what runs after the upload answers.

The file is read here, in memory, then dropped when this returns. What the model wrote goes
to the PendingImport (memory) and nowhere else. Only token counts reach the database.
"""

import asyncio
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime

from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.repositories.user_repository import UserRepository
from db.tables.merchant import Merchant
from db.tables.user import User
from services.ai_settings_service import AiSettingsService, AiSetup
from services.ai_types import AiCall, MerchantGuess, Reply
from services.inference import inference_of
from services.catalog import UNSORTED
from services.category_service import CategoryService
from services.descriptor import descriptor_key
from services.errors import (
    AiNotConfigured,
    AiZdrUnconfirmed,
    DomainError,
    StatementUnreadable,
)
from services.import_types import ImportRow
from services.installments import installment_of
from services.card_match import method_for_card
from services.markdown_table import card_line, parse_table
from services.merchant_matcher import Match, MerchantMatcher
from services.duplicates import looks_imported
from services.pending_imports import PendingImport, SeenBefore
from services.prompt_service import PromptService
from services.prompts import render
from services.repeat_finder import RepeatFinder
from services.statement_files import StatementFile, extract
from services.tabular import Context, ParsedRow, ParsedTable
from services.usage_service import UsageService

# Below this, the AI couldn't tell: the merchant is filed as Unsorted until the person says.
UNKNOWN_BELOW = 40
_GUESS_BATCH = 60

FAILURE_CODES: dict[str, str] = {
    "AiNotConfigured": "ai_not_configured",
    "AiZdrUnconfirmed": "ai_zdr_unconfirmed",
    "AiRetentionNotNone": "ai_retention_not_none",
    "AiKeyRejected": "ai_key_rejected",
    "AiBusy": "ai_busy",
    "AiUnavailable": "ai_unavailable",
    "AiRefused": "ai_refused",
    "AiRequestRejected": "ai_request_rejected",
    "StatementUnreadable": "statement_unreadable",
    "AiAnswerUnreadable": "ai_answer_unreadable",
    "PdfPasswordNeeded": "pdf_password_needed",
    "PdfPasswordWrong": "pdf_password_wrong",
    "FileUnreadable": "file_unreadable",
    "FileNotSupported": "file_not_supported",
    "UnknownProvider": "ai_not_configured",
    "UnknownModel": "ai_not_configured",
}


@dataclass(frozen=True, slots=True)
class ReaderRepositories:
    """What reading an import touches."""

    users: UserRepository
    merchants: MerchantRepository
    descriptors: MerchantDescriptorRepository
    transactions: TransactionRepository
    payment_methods: PaymentMethodRepository


@dataclass(frozen=True, slots=True)
class ReaderServices:
    """The services reading an import uses."""

    ai: AiSettingsService
    prompts: PromptService
    usage: UsageService
    categories: CategoryService


class ImportReader:
    """Turns a pending import in `reading` into one that's `ready` (or `failed`)."""

    def __init__(
        self,
        repositories: ReaderRepositories,
        services: ReaderServices,
        currencies: tuple[str, ...],
        clock: tuple[Callable[[], datetime], Callable[[], date]],
    ) -> None:
        self._repos = repositories
        self._services = services
        self._currencies = currencies
        self._now, self._today = clock

    async def process(self, item: PendingImport, upload: StatementFile, note: str = "") -> None:
        """Read and match. Failures end in `failed` with a code, never in an exception.
        `note` is what the person told the AI about a previous reading of the same file."""
        user = await self._repos.users.get(item.user_id)
        if user is None or item.status != "reading":
            return
        try:
            await self._read_and_match(item, user, upload, note)
        except DomainError as error:
            item.status = "failed"
            item.error_code = FAILURE_CODES.get(type(error).__name__, "unexpected")
            item.forget_content()
        item.finished_at = self._now()

    async def _count(
        self, item: PendingImport, user: User, sent: tuple[AiSetup, AiCall, str], reply: Reply
    ) -> None:
        """Record what a call cost, and keep it on the import for the nerd view. `sent`: the
        setup, the call made and its job."""
        setup, call, job = sent
        cost = await self._services.usage.record(user, job, setup, reply.usage)
        outcome = (reply.usage, reply.trace, cost)
        item.log(inference_of(job, call, setup.key_source, outcome, self._now()))

    async def _read_and_match(
        self, item: PendingImport, user: User, upload: StatementFile, note: str
    ) -> None:
        ctx = Context(self._today(), user.main_currency, self._currencies)
        extracted = await asyncio.to_thread(extract, upload, ctx)
        item.how = extracted.how
        setup: AiSetup | None = None
        if extracted.table is not None:
            table: ParsedTable = extracted.table
        else:
            setup = await self._services.ai.setup(user)
            item.model = setup.model.label
            source = extracted.document if extracted.document is not None else extracted.text
            system = render(self._services.prompts.reading(user, note))
            reply = await setup.gateway.read_statement(setup.reading, source, system)
            await self._count(item, user, (setup, setup.reading, "reading"), reply)
            item.markdown = reply.value
            item.card = card_line(reply.value)
            table = parse_table(reply.value, ctx)
        if not table.rows:
            raise StatementUnreadable(f"{len(table.skipped)} rows, none usable")
        item.skipped = Counter(row.reason for row in table.skipped)
        item.status = "matching"
        item.rows = await self._match(item, user, list(table.rows), setup)
        await self._mark_repeats(item, user)
        methods = await self._repos.payment_methods.list_for(user.id)
        item.payment_method_id = method_for_card(item.card, [(str(m.id), m.name) for m in methods])
        item.status = "ready"

    async def _mark_repeats(self, item: PendingImport, user: User) -> None:
        """Lines already on record are shown as such and not added again. When most of the
        statement is, say so for all of it: the same file again, or the same statement from
        another file (a screenshot of the PDF)."""
        found = await RepeatFinder(self._repos.transactions).repeated(user.id, item.rows)
        item.rows = [replace(r, match="duplicate") if r.index in found else r for r in item.rows]
        if item.seen is None and looks_imported(len(item.rows), len(found)):
            item.seen = SeenBefore("content", lines=len(found))

    async def _setup_for_guesses(
        self, item: PendingImport, user: User, setup: AiSetup | None
    ) -> AiSetup | None:
        """A file read here may still need the AI for unknown merchants; without it, they stay
        unknown and the import says why."""
        if setup is not None:
            return setup
        try:
            setup = await self._services.ai.setup(user)
        except (AiNotConfigured, AiZdrUnconfirmed) as error:
            item.notice = FAILURE_CODES[type(error).__name__]
            return None
        item.model = setup.model.label
        return setup

    async def _match(
        self,
        item: PendingImport,
        user: User,
        parsed: list[ParsedRow],
        setup: AiSetup | None,
    ) -> list[ImportRow]:
        matcher = MerchantMatcher(
            await self._repos.merchants.list_for(user.id),
            await self._repos.descriptors.list_for(user.id),
        )
        to_guess = sorted(
            {
                descriptor_key(r.descriptor): r.descriptor
                for r in parsed
                if not matcher.find(r.descriptor)
            }.values()
        )
        guesses: dict[str, MerchantGuess] = {}
        ask_below = await self._services.ai.ask_below(user)
        ids = await self._services.categories.ids(user)
        if to_guess:
            setup = await self._setup_for_guesses(item, user, setup)
            if setup is not None:
                guesses = await self._guess(item, user, (to_guess, ids), setup)
        rows = []
        for index, row in enumerate(parsed):
            found = matcher.find(row.descriptor)
            guess = guesses.get(descriptor_key(row.descriptor))
            if found is None and guess is not None and _trusted(guess, ask_below, ids):
                named = matcher.by_name(guess.merchant)
                found = Match(named, None, "name") if named is not None else None
            if found is not None:
                rows.append(_known_row(index, row, found, _usable(guess, ids)))
            else:
                rows.append(_guessed_row(index, row, guess, ids))
        return rows

    async def _guess(
        self,
        item: PendingImport,
        user: User,
        asked: tuple[list[str], tuple[str, ...]],
        setup: AiSetup,
    ) -> dict[str, MerchantGuess]:
        descriptors, ids = asked
        system = render(await self._services.prompts.merchant(user, setup.ask_below))
        found: dict[str, MerchantGuess] = {}
        for start in range(0, len(descriptors), _GUESS_BATCH):
            batch = descriptors[start : start + _GUESS_BATCH]
            reply = await setup.gateway.guess_merchants(setup.merchant, system, batch, list(ids))
            await self._count(item, user, (setup, setup.merchant, "merchants"), reply)
            for guess in reply.value:
                found[descriptor_key(guess.descriptor)] = guess
        return found


def _trusted(guess: MerchantGuess, ask_below: int, ids: tuple[str, ...]) -> bool:
    return guess.category in ids and guess.confidence >= ask_below


def _usable(guess: MerchantGuess | None, ids: tuple[str, ...]) -> MerchantGuess | None:
    """The guess, when it's good enough to say what one line was even though the merchant is
    known; else None."""
    if guess is not None and guess.category in ids and guess.confidence >= UNKNOWN_BELOW:
        return guess
    return None


def _line_category(found: Match, guess: MerchantGuess | None) -> str:
    """One line's category: what the AI said about this very line (a PedidosYa market order
    is groceries, a restaurant order dining), else what memory learned for this descriptor,
    else the merchant's. `guess` is already a usable one, or None."""
    if guess is not None:
        return guess.category
    if found.descriptor is not None and found.descriptor.category:
        return found.descriptor.category
    return UNSORTED if found.merchant.status == "unknown" else found.merchant.category


def _installment(row: ParsedRow) -> tuple[int | None, int | None]:
    if row.kind != "installment":
        return None, None
    found = installment_of(row.descriptor)
    return (found.number, found.count) if found else (None, None)


def _known_row(index: int, row: ParsedRow, found: Match, guess: MerchantGuess | None) -> ImportRow:
    """A row whose merchant memory knows. `guess`: the AI's word on this very line, only
    when it's good enough to use."""
    merchant: Merchant = found.merchant
    number, count = _installment(row)
    return ImportRow(
        index=index,
        occurred_on=row.occurred_on.isoformat(),
        descriptor=row.descriptor,
        currency=row.currency,
        amount_minor=row.amount_minor,
        match=found.how,
        merchant_id=str(merchant.id),
        descriptor_id=str(found.descriptor.id) if found.descriptor else None,
        name=merchant.name,
        category=_line_category(found, guess),
        confidence=merchant.confidence,
        reason=guess.reason.strip()[:400] if guess else merchant.reason,
        kind=row.kind,
        installment_number=number,
        installment_count=count,
    )


def _guessed_row(
    index: int, row: ParsedRow, guess: MerchantGuess | None, ids: tuple[str, ...]
) -> ImportRow:
    """A row whose merchant memory doesn't know: the AI's guess, or nothing."""
    confidence = max(0, min(100, guess.confidence)) if guess else 0
    valid = guess is not None and guess.category in ids
    known = valid and confidence >= UNKNOWN_BELOW
    name = guess.merchant.strip()[:80] if guess and guess.merchant.strip() else row.descriptor[:80]
    number, count = _installment(row)
    return ImportRow(
        index=index,
        occurred_on=row.occurred_on.isoformat(),
        descriptor=row.descriptor,
        currency=row.currency,
        amount_minor=row.amount_minor,
        kind=row.kind,
        installment_number=number,
        installment_count=count,
        match="ai" if known else "unknown",
        merchant_id=None,
        descriptor_id=None,
        name=name,
        category=guess.category if known and guess else UNSORTED,
        confidence=confidence if valid else 0,
        reason=guess.reason.strip()[:400] if guess else "",
    )

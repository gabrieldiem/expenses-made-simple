"""Read an uploaded statement and match every purchase: what runs after the upload answers.

The file is read here, in memory, then dropped when this returns. What the model wrote goes
to the PendingImport (memory) and nowhere else. Only token counts reach the database.
"""

import asyncio
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.repositories.user_repository import UserRepository
from db.tables.merchant import Merchant
from db.tables.user import User
from services.ai_settings_service import AiSettingsService, AiSetup
from services.ai_types import MerchantGuess, Usage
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
from services.pending_imports import PendingImport
from services.prompt_service import PromptService
from services.prompts import render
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
        self, item: PendingImport, user: User, setup: AiSetup, job: str, usage: Usage
    ) -> None:
        cost = await self._services.usage.record(user, job, (setup.model, setup.key_source), usage)
        item.count(usage, cost)

    async def recategorize(self, item: PendingImport, note: str) -> None:
        """Guess every row's merchant and category again, with what the person said about the
        last guesses. Runs on an import the caller moved to `matching`; it ends `ready` either
        way: with new rows, or with the old ones and a notice saying why the AI couldn't help."""
        user = await self._repos.users.get(item.user_id)
        if user is None or item.status != "matching":
            return
        try:
            await self._guess_again(item, user, note)
            item.notice = None
        except DomainError as error:
            item.notice = FAILURE_CODES.get(type(error).__name__, "unexpected")
        item.status = "ready"

    async def _guess_again(self, item: PendingImport, user: User, note: str) -> None:
        parsed = [
            ParsedRow(
                r.index,
                date.fromisoformat(r.occurred_on),
                r.descriptor,
                r.currency,
                r.amount_minor,
                r.kind,
            )
            for r in item.rows
        ]
        setup = await self._services.ai.setup(user)
        item.model = setup.model.label
        item.rows = await self._match(item, user, parsed, setup, _Guessing(note, every=True))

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
            await self._count(item, user, setup, "reading", reply.usage)
            item.markdown = reply.value
            item.card = card_line(reply.value)
            table = parse_table(reply.value, ctx)
        if not table.rows:
            raise StatementUnreadable(f"{len(table.skipped)} rows, none usable")
        item.skipped = Counter(row.reason for row in table.skipped)
        item.status = "matching"
        item.rows = await self._match(item, user, list(table.rows), setup, _Guessing())
        methods = await self._repos.payment_methods.list_for(user.id)
        item.payment_method_id = method_for_card(item.card, [(str(m.id), m.name) for m in methods])
        item.status = "ready"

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
        guessing: "_Guessing",
    ) -> list[ImportRow]:
        matcher = MerchantMatcher(
            await self._repos.merchants.list_for(user.id),
            await self._repos.descriptors.list_for(user.id),
        )
        to_guess = sorted(
            {
                descriptor_key(r.descriptor): r.descriptor
                for r in parsed
                if guessing.every or not matcher.find(r.descriptor)
            }.values()
        )
        guesses: dict[str, MerchantGuess] = {}
        ask_below = await self._services.ai.ask_below(user)
        ids = await self._services.categories.ids(user)
        if to_guess:
            setup = await self._setup_for_guesses(item, user, setup)
            if setup is not None:
                guesses = await self._guess(item, user, (to_guess, ids), setup, guessing.note)
        rows = []
        for index, row in enumerate(parsed):
            found = matcher.find(row.descriptor)
            guess = guesses.get(descriptor_key(row.descriptor))
            if found is None and guess is not None and _trusted(guess, ask_below, ids):
                named = matcher.by_name(guess.merchant)
                found = Match(named, None, "name") if named is not None else None
            if found is not None:
                rows.append(await self._known_row(user, index, row, found, _usable(guess, ids)))
            else:
                rows.append(_guessed_row(index, row, guess, ids))
        return rows

    async def _known_row(
        self, user: User, index: int, row: ParsedRow, found: Match, guess: MerchantGuess | None
    ) -> ImportRow:
        """A row whose merchant memory knows. `guess`: the AI's word on this very line, only
        when it's good enough to use."""
        merchant: Merchant = found.merchant
        duplicate = await self._repos.transactions.exists(
            user.id, merchant.id, row.occurred_on, row.amount_minor, row.currency
        )
        number, count = _installment(row)
        return ImportRow(
            index=index,
            occurred_on=row.occurred_on.isoformat(),
            descriptor=row.descriptor,
            currency=row.currency,
            amount_minor=row.amount_minor,
            match="duplicate" if duplicate else found.how,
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

    async def _guess(
        self,
        item: PendingImport,
        user: User,
        asked: tuple[list[str], tuple[str, ...]],
        setup: AiSetup,
        note: str,
    ) -> dict[str, MerchantGuess]:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        descriptors, ids = asked
        system = render(await self._services.prompts.merchant(user, setup.ask_below, note))
        found: dict[str, MerchantGuess] = {}
        for start in range(0, len(descriptors), _GUESS_BATCH):
            batch = descriptors[start : start + _GUESS_BATCH]
            reply = await setup.gateway.guess_merchants(setup.merchant, system, batch, list(ids))
            await self._count(item, user, setup, "merchants", reply.usage)
            for guess in reply.value:
                found[descriptor_key(guess.descriptor)] = guess
        return found


@dataclass(frozen=True, slots=True)
class _Guessing:
    """What to ask the merchant model: only the descriptors memory doesn't know, or `every`
    one again, with the person's `note` about the last guesses."""

    note: str = ""
    every: bool = False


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

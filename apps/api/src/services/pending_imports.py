"""Imports waiting to be added or discarded, held in this process's memory and nowhere else.

Statements and what the model wrote about them are never stored: the uploaded file lives only
in the coroutine that reads it, and the table the model returned, the matched rows and their
reasons live here until the person adds or discards the import, or `keep` runs out. Only the
purchases they add reach the database.

One process holds them, so the api must run with one worker (WEB_CONCURRENCY=1, the default):
with more, a poll can land on a worker that never saw the upload.
"""

import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from services.ai_types import Usage
from services.assistant_types import Conversation
from services.errors import TooManyImports
from services.import_types import ImportRow
from services.inference import Inference

READING = ("reading", "matching")


@dataclass(frozen=True, slots=True)
class SeenBefore:
    """Why this import may repeat one already made. `kind`: content (`lines` of its lines are on
    record already: the same statement, from this file or another) or pending (the same file,
    as `file_name`, is waiting in another import)."""

    kind: str
    file_name: str = ""
    lines: int = 0


@dataclass(slots=True)
class PendingImport:
    # pylint: disable=too-many-instance-attributes
    """An import in memory. `how`: table (read here), text or vision (read by the model).
    `notice`: a code for something the person should know (guesses skipped, and why)."""

    id: uuid.UUID
    user_id: uuid.UUID
    file_name: str
    media_type: str
    size_bytes: int
    created_at: datetime
    status: str = "reading"
    error_code: str | None = None
    notice: str | None = None
    how: str | None = None
    model: str = ""
    markdown: str = ""
    # The card the statement says it's for (network, bank, last digits), and what paid for it:
    # one of the person's payment methods, by id.
    card: str = ""
    payment_method_id: str | None = None
    rows: list[ImportRow] = field(default_factory=list)
    assistant: Conversation = field(default_factory=Conversation)
    skipped: Counter = field(default_factory=Counter)
    added_count: int = 0
    finished_at: datetime | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal(0)
    # Every AI call made for it, for the nerd view.
    inferences: list[Inference] = field(default_factory=list)
    # SHA-256 of the uploaded file, to recognize it while both wait; like the rest of the
    # import, it's only in memory.
    file_sha256: str = ""
    seen: SeenBefore | None = None

    def count(self, usage: Usage, cost: Decimal) -> None:
        """Add one AI call's tokens and cost."""
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.cost_usd += cost

    def log(self, inference: Inference) -> None:
        """Count one AI call and keep it for the nerd view."""
        self.count(inference.usage, inference.cost_usd)
        self.inferences.append(inference)

    def forget_content(self) -> None:
        """Drop what was read: once added or discarded, only the counts stay."""
        self.markdown, self.rows, self.card = "", [], ""
        self.assistant = Conversation()
        self.inferences = []


class PendingImports:
    """Every pending import of every person, by id. One per process (dependencies.py)."""

    def __init__(self, now: Callable[[], datetime], keep: timedelta, max_pending: int) -> None:
        self._now = now
        self._keep = keep
        self._max_pending = max_pending
        self._items: dict[uuid.UUID, PendingImport] = {}

    def _purge(self) -> None:
        cutoff = self._now() - self._keep
        for key in [k for k, item in self._items.items() if item.created_at < cutoff]:
            del self._items[key]

    def start(
        self, user_id: uuid.UUID, file_name: str, media_type: str, size: int
    ) -> PendingImport:
        """A new import, being read. TooManyImports when they have too many unfinished."""
        self._purge()
        waiting = [i for i in self._items.values() if i.user_id == user_id and i.status != "added"]
        if len(waiting) >= self._max_pending:
            raise TooManyImports(str(user_id))
        item = PendingImport(uuid.uuid4(), user_id, file_name, media_type, size, self._now())
        self._items[item.id] = item
        return item

    def get(self, user_id: uuid.UUID, import_id: uuid.UUID) -> PendingImport | None:
        """One of theirs, if it hasn't been forgotten."""
        self._purge()
        item = self._items.get(import_id)
        return item if item is not None and item.user_id == user_id else None

    def list(self, user_id: uuid.UUID) -> list[PendingImport]:
        """Theirs, newest first."""
        self._purge()
        mine = [i for i in self._items.values() if i.user_id == user_id]
        return sorted(mine, key=lambda i: i.created_at, reverse=True)

    def discard(self, user_id: uuid.UUID, import_id: uuid.UUID) -> bool:
        """Forget one of theirs now."""
        item = self.get(user_id, import_id)
        if item is None:
            return False
        del self._items[item.id]
        return True

    def forget_user(self, user_id: uuid.UUID) -> None:
        """Forget everything of someone (account deleted, logged out)."""
        for key in [k for k, i in self._items.items() if i.user_id == user_id]:
            del self._items[key]

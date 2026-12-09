"""The import assistant: an AI that sees a whole import and everything the app knows about the
person, and proposes changes for them to approve, or asks.

The model only proposes. Every action is checked here before it's shown (rows that exist,
categories and payment methods that are theirs or proposed alongside), and applied here, through
ImportEditor, only once the person approves it. The conversation lives in the pending import,
in memory; it is never stored or logged.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from logging import Logger
from typing import Any
from uuid import UUID, uuid4

from db.repositories.user_repository import UserRepository
from db.tables.user import User
from services.ai_settings_service import AiSettingsService
from services.ai_types import ChatTurn
from services.assistant_types import Proposal, ProposedAction, Question, Turn
from services.errors import (
    AiNotConfigured,
    AiZdrUnconfirmed,
    DomainError,
    ProposalNotFound,
    UnknownCategory,
)
from services.import_edits import ImportEditor
from services.import_reader import FAILURE_CODES
from services.import_types import ImportRow
from services.inference import inference_of
from services.payment_method_service import KINDS
from services.pending_imports import PendingImport
from services.prompt_service import PromptService
from services.prompts import (
    ACTION_TYPES,
    FIRST_LOOK,
    NEW,
    AssistantFacts,
    ContextLine,
    assistant_context,
    assistant_prompt,
    assistant_schema,
    render,
)
from services.usage_service import UsageService

MAX_ACTIONS = 60
MAX_QUESTIONS = 3
MAX_OPTIONS = 4
_LIMITS = {"message": 600, "why": 160, "question": 240, "option": 80}
# Lengths each action's value may have, as the tables store them.
_VALUE_MAX = {
    "set_merchant": 80,
    "add_note": 200,
    "new_payment_method": 40,
    "new_category": 40,
    "add_rule": 300,
}
# Things that others refer to are made first.
_ORDER = {"new_category": 0, "new_payment_method": 1}
_ROWS_EDITABLE = ("set_category", "set_merchant", "leave_out", "put_back")


@dataclass(frozen=True, slots=True)
class AssistantParts:
    """What the assistant reads and calls."""

    users: UserRepository
    ai: AiSettingsService
    prompts: PromptService
    usage: UsageService
    logger: Logger
    now: Callable[[], datetime]


class ImportAssistant:
    """Answers the person on one import, and applies what they approve."""

    def __init__(
        self, parts: AssistantParts, editor: ImportEditor, new_id: Callable[[], str] | None = None
    ) -> None:
        self._parts = parts
        self._editor = editor
        self._new_id = new_id or (lambda: uuid4().hex[:8])

    async def respond(self, item: PendingImport, first_look: bool = False) -> None:
        """The assistant's next answer, added to the conversation. Never raises: a failure is a
        notice on the conversation, and on a first look a server without AI says nothing."""
        conversation = item.assistant
        try:
            user = await self._parts.users.get(item.user_id)
            if user is not None:
                await self._answer(item, user)
            conversation.notice = None
        except (AiNotConfigured, AiZdrUnconfirmed) as error:
            conversation.notice = None if first_look else FAILURE_CODES[type(error).__name__]
        except DomainError as error:
            conversation.notice = FAILURE_CODES.get(type(error).__name__, "unexpected")
        finally:
            conversation.busy = False

    async def _answer(self, item: PendingImport, user: User) -> None:
        setup = await self._parts.ai.setup(user)
        facts = await self._parts.prompts.assistant(user, setup.ask_below)
        system = render(assistant_prompt(facts))
        turns = _history(item, _context(item, facts))
        reply = await setup.gateway.assist(setup.merchant, system, turns, assistant_schema())
        cost = await self._parts.usage.record(user, "assistant", setup, reply.usage)
        outcome = (reply.usage, reply.trace, cost)
        item.log(
            inference_of("assistant", setup.merchant, setup.key_source, outcome, self._parts.now())
        )
        message, proposal = self._proposal(reply.value, item, facts)
        raw = json.dumps(reply.value, ensure_ascii=False)
        item.assistant.turns.append(Turn("assistant", message, proposal, raw))

    def _proposal(
        self, answer: dict[str, Any], item: PendingImport, facts: AssistantFacts
    ) -> tuple[str, Proposal]:
        """What the model proposed, keeping only actions the app can carry out."""
        raw_actions = [a for a in answer.get("actions") or [] if isinstance(a, dict)]
        checker = _Checker(item.rows, facts, raw_actions)
        seen = _already_proposed(item)
        actions, dropped = [], []
        for raw in raw_actions[:MAX_ACTIONS]:
            fields = checker.check(raw)
            if fields is None:
                dropped.append(str(raw.get("type"))[:24])
            elif _signature(fields) not in seen:
                seen.add(_signature(fields))
                actions.append(ProposedAction(self._new_id(), *fields))
        if dropped:
            # Only the action types: what they named could be the person's.
            self._parts.logger.info(
                "The assistant proposed %d actions the app can't do: %s",
                len(dropped),
                ", ".join(dropped),
            )
        questions = [
            Question(self._new_id(), text, options)
            for text, options in (_question(q) for q in (answer.get("questions") or []))
            if text
        ][:MAX_QUESTIONS]
        message = str(answer.get("message") or "").strip()[: _LIMITS["message"]]
        return message, Proposal(self._new_id(), actions, questions)

    async def apply(
        self, user: User, item: PendingImport, proposal_id: str, chosen: list[str]
    ) -> None:
        """Carry out the actions of one open proposal the person kept; the rest are skipped.
        An action the app refuses (a rule over the limit) is marked failed, and the others
        still go through. No actions at all dismisses the proposal."""
        proposal = _open_proposal(item, proposal_id)
        made: dict[str, str] = {}
        for action in sorted(proposal.actions, key=lambda a: _ORDER.get(a.type, 2)):
            if action.id not in chosen:
                action.state = "skipped"
                continue
            try:
                await self._apply_one(user, item, action, made)
                action.state = "applied"
            except DomainError:
                action.state = "failed"
        proposal.state = "answered"

    async def _apply_one(
        self, user: User, item: PendingImport, action: ProposedAction, made: dict[str, str]
    ) -> None:
        # pylint: disable=too-many-return-statements
        editor, kind = self._editor, action.type
        if kind == "new_category":
            made[_key(action.value)] = (await editor.make_category(user, action.value, None)).id
        elif kind == "new_payment_method":
            method = await editor.make_payment_method(user, action.value, action.detail)
            made[_key(action.value)] = str(method.id)
        elif kind == "set_category":
            category = await self._resolved_category(user, action.value, made)
            await editor.set_category(user, item, action.rows, category)
        elif kind == "set_merchant":
            await editor.set_merchant(user, item, action.rows, action.value)
        elif kind in ("leave_out", "put_back"):
            editor.set_included(item, action.rows, kind == "put_back")
        elif kind == "add_note":
            editor.set_note(item, action.rows, action.value)
        elif kind == "use_payment_method":
            target = made.get(_key(action.value)) if action.value.startswith(NEW) else action.value
            if target is None:
                raise ProposalNotFound(action.value)
            await editor.set_payment_method(user, item, _uuid(target))
        elif kind == "add_rule":
            await editor.add_rule(user, action.value)

    async def _resolved_category(self, user: User, value: str, made: dict[str, str]) -> str:
        """A category id: as given, or the one made (or already theirs) for new:<name>."""
        if not value.startswith(NEW):
            return value
        if _key(value) in made:
            return made[_key(value)]
        found = await self._editor.own_category(user, value[len(NEW) :])
        if found is None:
            raise UnknownCategory(value)
        return found


def _signature(fields: tuple[str, list[int], str, str, str]) -> tuple[str, tuple[int, ...], str]:
    """What makes two proposed changes the same change: type, lines and value."""
    kind, rows, value, _, _ = fields
    return kind, tuple(rows), value.strip().lower()


def _already_proposed(item: PendingImport) -> set[tuple[str, tuple[int, ...], str]]:
    """Changes earlier answers proposed that are still on screen or already applied: a new
    answer doesn't repeat them."""
    return {
        _signature((a.type, a.rows, a.value, a.detail, a.why))
        for turn in item.assistant.turns
        if turn.proposal is not None
        for a in turn.proposal.actions
        if a.state in ("proposed", "applied")
    }


def _key(value: str) -> str:
    """How a name is matched between `new_category` and `new:<name>`."""
    name = value[len(NEW) :] if value.startswith(NEW) else value
    return name.strip().lower()


def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise ProposalNotFound(value) from error


def _open_proposal(item: PendingImport, proposal_id: str) -> Proposal:
    for turn in item.assistant.turns:
        if turn.proposal is not None and turn.proposal.id == proposal_id:
            if turn.proposal.state == "open":
                return turn.proposal
    raise ProposalNotFound(proposal_id)


def _question(raw: Any) -> tuple[str, tuple[str, ...]]:
    if not isinstance(raw, dict):
        return "", ()
    options = tuple(
        str(o).strip()[: _LIMITS["option"]] for o in raw.get("options") or [] if str(o).strip()
    )[:MAX_OPTIONS]
    return str(raw.get("text") or "").strip()[: _LIMITS["question"]], options


class _Checker:
    """Says whether one proposed action can be carried out, and cleans it up."""

    def __init__(
        self, rows: list[ImportRow], facts: AssistantFacts, actions: list[dict[str, Any]]
    ) -> None:
        self._all = {r.index for r in rows}
        self._editable = {r.index for r in rows if r.match != "duplicate"}
        self._categories = {c.id for c in facts.categories}
        self._own_names = {(c.name or "").lower() for c in facts.categories if c.name}
        self._category_by_name = {
            **{c.id.lower(): c.id for c in facts.categories},
            **{(c.name or "").lower(): c.id for c in facts.categories if c.name},
        }
        self._methods = {m.id for m in facts.methods}
        self._method_by_name = {m.name.lower(): m.id for m in facts.methods}
        self._new = {
            kind: {_key(str(a.get("value") or "")) for a in actions if a.get("type") == kind}
            for kind in ("new_category", "new_payment_method")
        }

    def check(self, raw: dict[str, Any]) -> tuple[str, list[int], str, str, str] | None:
        """(type, rows, value, detail, why) when it can be done; None otherwise."""
        kind = str(raw.get("type") or "")
        rows = sorted({r for r in raw.get("rows") or [] if isinstance(r, int)})
        value = str(raw.get("value") or "").strip()
        detail = str(raw.get("detail") or "").strip()
        why = str(raw.get("why") or "").strip()[: _LIMITS["why"]]
        value = self._resolved(kind, value)
        if kind not in ACTION_TYPES or not self._fits(kind, rows, value):
            return None
        if kind == "new_payment_method":
            detail = detail if detail in KINDS else "card"
        return kind, rows if self._uses_rows(kind) else [], value, detail, why

    def _resolved(self, kind: str, value: str) -> str:
        """A category or card named the way people say it, made into what the app needs: its
        id, or new:<name> when the same answer creates it."""
        if kind not in ("set_category", "use_payment_method") or value.startswith(NEW):
            return value
        if kind == "set_category":
            known, made, by_name = self._categories, "new_category", self._category_by_name
        else:
            known, made, by_name = self._methods, "new_payment_method", self._method_by_name
        if value in known:
            return value
        if _key(value) in self._new[made]:
            return NEW + value
        return by_name.get(_key(value), value)

    @staticmethod
    def _uses_rows(kind: str) -> bool:
        return kind in _ROWS_EDITABLE or kind == "add_note"

    def _fits(self, kind: str, rows: list[int], value: str) -> bool:
        if kind in _ROWS_EDITABLE and not (rows and set(rows) <= self._editable):
            return False
        if kind == "add_note" and not (rows and set(rows) <= self._all):
            return False
        if kind in _VALUE_MAX and not 0 < len(value) <= _VALUE_MAX[kind]:
            return False
        if kind == "set_category":
            return value in self._categories or self._is_new("new_category", value)
        if kind == "use_payment_method":
            return value in self._methods or self._is_new("new_payment_method", value)
        return True

    def _is_new(self, kind: str, value: str) -> bool:
        if not value.startswith(NEW):
            return False
        name = _key(value)
        return name in self._new[kind] or (kind == "new_category" and name in self._own_names)


def _context(item: PendingImport, facts: AssistantFacts) -> str:
    methods = {m.id: m.name for m in facts.methods}
    lines = [
        ContextLine(
            index=r.index,
            date=r.occurred_on,
            descriptor=r.descriptor,
            amount=f"{r.currency} {r.amount_minor / 100:.2f}",
            merchant=r.name,
            category=r.category,
            how=f"ai {r.confidence}%" if r.match == "ai" else r.match,
            included=r.included,
            note=r.note,
        )
        for r in item.rows
    ]
    paid_with = methods.get(item.payment_method_id or "", "")
    return assistant_context(item.card, paid_with, lines)


def _history(item: PendingImport, context: str) -> list[ChatTurn]:
    """The conversation as the model gets it: person and assistant taking turns, starting and
    ending with the person. The import as it is now goes into the last message, so the model
    always sees the lines after the changes already applied."""
    turns: list[ChatTurn] = []
    for turn in item.assistant.turns:
        if turn.role == "assistant":
            if not turns:
                turns.append(ChatTurn("person", FIRST_LOOK))
            turns.append(ChatTurn("assistant", turn.raw))
        elif turns and turns[-1].role == "person":
            turns[-1] = ChatTurn("person", f"{turns[-1].text}\n\n{turn.text}")
        else:
            turns.append(ChatTurn("person", turn.text))
    if not turns or turns[-1].role == "assistant":
        turns.append(ChatTurn("person", FIRST_LOOK if not turns else ""))
    last = turns[-1].text.strip() or FIRST_LOOK
    turns[-1] = ChatTurn("person", f"{context}\n\n{last}")
    return turns

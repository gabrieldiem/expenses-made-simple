"""The conversation with the import assistant. It lives in the pending import, in memory, and
goes when the import does; only what the person approves is stored."""

from dataclasses import dataclass, field

# What happened to a proposed action: still proposed, applied, left out by the person, or
# applied and refused by the app (a rule over the limit, a line that's gone).
ACTION_STATES = ("proposed", "applied", "skipped", "failed")


@dataclass(slots=True)
class ProposedAction:
    # pylint: disable=too-many-instance-attributes
    """One change the assistant proposes. `value` and `detail` mean what prompts.py tells the
    model for each `type`; the app checked them before showing them."""

    id: str
    type: str
    rows: list[int]
    value: str
    detail: str
    why: str
    state: str = "proposed"


@dataclass(frozen=True, slots=True)
class Question:
    """Something the assistant needs to know, with options to click."""

    id: str
    text: str
    options: tuple[str, ...]


@dataclass(slots=True)
class Proposal:
    """What one answer proposes. `state`: open until the person applies or dismisses it."""

    id: str
    actions: list[ProposedAction]
    questions: list[Question]
    state: str = "open"


@dataclass(slots=True)
class Turn:
    """One message: the person's words, or the assistant's message and proposal. `raw` keeps
    the assistant's JSON, which is how its earlier answers go back to the model."""

    role: str
    text: str
    proposal: Proposal | None = None
    raw: str = ""


@dataclass(slots=True)
class Conversation:
    """The whole exchange on one import, and whether the assistant is answering right now.
    `notice`: a code saying why its last answer didn't come."""

    turns: list[Turn] = field(default_factory=list)
    busy: bool = False
    notice: str | None = None

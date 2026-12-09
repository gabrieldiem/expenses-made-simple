"""Whether a statement line repeats a purchase already on record: the same statement uploaded
twice, or read once from a PDF and once from a screenshot, whose descriptors come out a little
different. Pure: the caller loads the purchases around the lines' dates."""

import re
import uuid
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher

from services.descriptor import descriptor_key, descriptor_stem
from services.installments import installment_of

_NOT_LETTERS = re.compile(r"[^A-Z0-9]")
# How alike two descriptors must read (0–1) to be the same seller printed twice.
_ALIKE = 0.8
# A shorter descriptor inside a longer one counts only from this many letters on.
_CONTAINED_FROM = 5


@dataclass(frozen=True, slots=True)
class Recorded:
    # pylint: disable=too-many-instance-attributes
    """A purchase on record. `descriptor`: the statement line it came from, None when typed in
    by hand."""

    id: uuid.UUID
    occurred_on: date
    amount_minor: int
    currency: str
    merchant_id: str
    merchant_name: str
    descriptor: str | None


@dataclass(frozen=True, slots=True)
class Line:
    """A statement line about to be added. `merchant_id`: None when memory doesn't know it."""

    occurred_on: date
    amount_minor: int
    currency: str
    descriptor: str
    merchant_id: str | None
    name: str


def _letters(text: str) -> str:
    return _NOT_LETTERS.sub("", descriptor_stem(descriptor_key(text)))


def alike(a: str, b: str) -> bool:
    """Two descriptors (or names) for the same seller: the same stem, one inside the other, or
    close enough that a different reading of the same print explains the difference."""
    first, second = _letters(a), _letters(b)
    if not first or not second:
        return False
    if first == second:
        return True
    shorter, longer = sorted((first, second), key=len)
    if len(shorter) >= _CONTAINED_FROM and shorter in longer:
        return True
    return SequenceMatcher(None, first, second).ratio() >= _ALIKE


def _other_installment(line: Line, recorded: Recorded) -> bool:
    """Installments keep the purchase's date and amount: 3 of 6 isn't a repeat of 2 of 6."""
    if recorded.descriptor is None:
        return False
    mine, theirs = installment_of(line.descriptor), installment_of(recorded.descriptor)
    return mine is not None and theirs is not None and mine != theirs


def repeats(line: Line, recorded: Recorded) -> bool:
    """Same day, amount and currency, and the same seller by merchant, descriptor or name."""
    same_charge = (line.occurred_on, line.amount_minor, line.currency) == (
        recorded.occurred_on,
        recorded.amount_minor,
        recorded.currency,
    )
    if not same_charge or _other_installment(line, recorded):
        return False
    if line.merchant_id is not None and line.merchant_id == recorded.merchant_id:
        return True
    if recorded.descriptor is not None and alike(line.descriptor, recorded.descriptor):
        return True
    return alike(line.name, recorded.merchant_name)


def repeated(lines: list[Line], recorded: list[Recorded]) -> set[int]:
    """The positions of the lines already on record. Each purchase on record accounts for one
    line only, so two identical coffees on one statement stay two purchases."""
    left = list(recorded)
    found: set[int] = set()
    for position, line in enumerate(lines):
        match = next((r for r in left if repeats(line, r)), None)
        if match is not None:
            found.add(position)
            left.remove(match)
    return found


def looks_imported(lines: int, repeated_count: int) -> bool:
    """Most of a statement is already on record: it was imported before, maybe as another
    file (a screenshot of the same PDF)."""
    return 2 <= lines <= repeated_count * 2

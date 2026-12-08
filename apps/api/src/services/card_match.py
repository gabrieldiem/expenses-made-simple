"""Which of a person's cards a statement is for, from the card line the reading model copies."""

import re
from collections.abc import Sequence

_LAST_FOUR = re.compile(r"(?<!\d)(\d{4})(?!\d)")


def last_four(card: str) -> str | None:
    """The last group of exactly four digits in the card line: 4821 in "Visa Galicia ending
    4821". None when there isn't one."""
    found = _LAST_FOUR.findall(card)
    return found[-1] if found else None


def method_for_card(card: str, methods: Sequence[tuple[str, str]]) -> str | None:
    """The id of the one payment method whose name carries the card's last four digits; None
    when no method or more than one does. `methods`: (id, name) pairs."""
    digits = last_four(card)
    if digits is None:
        return None
    matches = [i for i, name in methods if digits in _LAST_FOUR.findall(name)]
    return matches[0] if len(matches) == 1 else None

"""Which installment a statement line is: "C.03/06", "CUOTA 3/6", "CUOTA 03 DE 06" or a
trailing "03/06". Only asked of lines the reading model marked as installments, because the same
shape also prints billing periods (MERPAGO*IPLAN 11/26 is November 2026's bill)."""

import re
from dataclasses import dataclass

_MARKS = (
    re.compile(r"\bC\.?\s*(\d{1,2})\s*/\s*(\d{1,2})\b", re.IGNORECASE),
    re.compile(r"\bCUOTAS?\s*(\d{1,2})\s*(?:/|DE)\s*(\d{1,2})\b", re.IGNORECASE),
    re.compile(r"(?:^|\s)(\d{1,2})\s*/\s*(\d{1,2})\s*$"),
)


@dataclass(frozen=True, slots=True)
class Installment:
    """The `number`th of `count` installments; `left` still to come after this one."""

    number: int
    count: int

    @property
    def left(self) -> int:
        """Installments still to come after this one."""
        return self.count - self.number


def installment_of(descriptor: str) -> Installment | None:
    """The installment marked in the descriptor, or None when it has no plausible mark."""
    for pattern in _MARKS:
        found = pattern.search(descriptor)
        if found:
            number, count = int(found.group(1)), int(found.group(2))
            if 1 <= number <= count and 2 <= count <= 99:
                return Installment(number, count)
    return None

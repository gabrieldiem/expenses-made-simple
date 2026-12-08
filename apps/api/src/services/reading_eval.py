"""Score a reading against the purchases a statement really has (resources/evals/reading)."""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from services.cells import plain
from services.tabular import ParsedRow

CASES = Path(__file__).resolve().parent.parent / "resources" / "evals" / "reading"


@dataclass(frozen=True, slots=True)
class Case:
    """One statement and its expected purchases."""

    name: str
    text: str
    expected: list[tuple[str, str, str, int]]
    today: date


@dataclass(frozen=True, slots=True)
class Score:
    """How a reading did. A purchase counts when date, currency and amount match; the
    descriptor is scored apart (right when it contains the expected text), since a small
    difference still matches merchant memory."""

    expected: int
    found: int
    matched: int
    exact_descriptors: int

    @property
    def recall(self) -> float:
        """Share of the real purchases that were found."""
        return self.matched / self.expected if self.expected else 1.0

    @property
    def precision(self) -> float:
        """Share of what was found that was a real purchase."""
        return self.matched / self.found if self.found else 1.0


def load_cases() -> list[Case]:
    """Every case, in name order. "Today" is the day after the last expected purchase."""
    cases = []
    for text_file in sorted(CASES.glob("*.txt")):
        expected = [
            tuple(row) for row in json.loads(text_file.with_suffix(".json").read_text("utf-8"))
        ]
        last = max(date.fromisoformat(row[0]) for row in expected)
        cases.append(Case(text_file.stem, text_file.read_text("utf-8"), expected, last))  # type: ignore[arg-type]
    return cases


def score(case: Case, rows: tuple[ParsedRow, ...]) -> Score:
    """Compare what was read with what the statement has."""
    remaining = list(case.expected)
    matched = exact = 0
    for row in rows:
        for wanted in remaining:
            if (row.occurred_on.isoformat(), row.currency, row.amount_minor) == (
                wanted[0],
                wanted[2],
                wanted[3],
            ):
                matched += 1
                # Free-form exports print a prefix ("Pago con QR KIOSCO X"): copying it is
                # right, so the expected text only has to be in what was read.
                exact += plain(wanted[1]) in plain(row.descriptor)
                remaining.remove(wanted)
                break
    return Score(len(case.expected), len(rows), matched, exact)

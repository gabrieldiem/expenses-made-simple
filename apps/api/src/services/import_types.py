"""One row of an import between reading and adding, stored as JSON on the import."""

from dataclasses import asdict, dataclass
from typing import Any

# How a row's merchant was found: an exact descriptor in memory, the same descriptor apart from
# reference codes, the AI's guess, nobody knows, or the purchase is already recorded.
MATCHES = ("memory", "pattern", "ai", "unknown", "duplicate")


@dataclass(frozen=True, slots=True)
class ImportRow:
    # pylint: disable=too-many-instance-attributes
    """A purchase read off a statement and matched against merchant memory."""

    index: int
    line: int
    occurred_on: str
    descriptor: str
    currency: str
    amount_minor: int
    match: str
    merchant_id: str | None
    name: str
    category: str
    confidence: int
    reason: str

    def to_json(self) -> dict[str, Any]:
        """For the JSONB column."""
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "ImportRow":
        """From the JSONB column."""
        return cls(**data)

"""One row of an import, between reading and adding. Lives in memory only."""

from dataclasses import dataclass

# How a row's merchant was found: its exact descriptor in memory, the same descriptor apart from
# reference codes, an AI guess naming a known merchant, a new AI guess, nobody knows, or the
# purchase is already recorded.
# The person (or the assistant, with their approval) can also set it themselves: edited.
MATCHES = ("memory", "pattern", "name", "ai", "unknown", "duplicate", "edited")


@dataclass(frozen=True, slots=True)
class ImportRow:
    # pylint: disable=too-many-instance-attributes
    """A purchase read off a statement and matched against merchant memory."""

    index: int
    occurred_on: str
    descriptor: str
    currency: str
    amount_minor: int
    match: str
    merchant_id: str | None
    descriptor_id: str | None
    name: str
    category: str
    confidence: int
    reason: str
    # purchase or installment; for an installment, which one of how many.
    kind: str = "purchase"
    installment_number: int | None = None
    installment_count: int | None = None
    # Whether it goes in when the import is added, and a note to keep with the purchase.
    included: bool = True
    note: str = ""

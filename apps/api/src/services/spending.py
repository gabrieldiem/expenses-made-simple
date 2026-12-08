"""How a purchase is filed and how much it's trusted, given its merchant."""

from db.tables.merchant import Merchant
from db.tables.transaction import Transaction
from services.catalog import UNSORTED

CONFIRMED = "confirmed"
GUESSED = "guessed"
UNKNOWN = "unknown"


def needs_review(merchant: Merchant, ask_below: int) -> bool:
    """A guess the person hasn't confirmed and the AI wasn't sure enough of."""
    return merchant.status != CONFIRMED and merchant.confidence < ask_below


def trust_of(merchant: Merchant, ask_below: int) -> str:
    """you (confirmed or added by hand), ai (a confident guess) or review (needs the person)."""
    if merchant.status == CONFIRMED:
        return "you"
    return "review" if needs_review(merchant, ask_below) else "ai"


def category_of(transaction: Transaction, merchant: Merchant) -> str:
    """The purchase's own category, else its merchant's; Unsorted while nobody knows."""
    if transaction.category:
        return transaction.category
    return UNSORTED if merchant.status == UNKNOWN else merchant.category

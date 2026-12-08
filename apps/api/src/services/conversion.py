"""Convert purchases into one currency with a person's rates."""

from db.tables.transaction import Transaction
from services.money import RateTable, month_start


def converted(transaction: Transaction, currency: str, rates: RateTable) -> int | None:
    """The purchase in `currency` at its own month's rate; None without a rate."""
    return rates.convert(
        transaction.amount_minor,
        transaction.currency,
        currency,
        month_start(transaction.occurred_on),
    )

"""Which lines of an import are purchases already on record (services/duplicates.py), against
what the database holds right now."""

import uuid
from datetime import date

from db.repositories.transaction_repository import TransactionRepository
from services.duplicates import Line, Recorded, repeated
from services.import_types import ImportRow


def _line(row: ImportRow) -> Line:
    return Line(
        occurred_on=date.fromisoformat(row.occurred_on),
        amount_minor=row.amount_minor,
        currency=row.currency,
        descriptor=row.descriptor,
        merchant_id=row.merchant_id,
        name=row.name,
    )


class RepeatFinder:
    """Loads the purchases around the lines' dates and asks the rule."""

    def __init__(self, transactions: TransactionRepository) -> None:
        self._transactions = transactions

    async def _recorded(self, user_id: uuid.UUID, start: date, end: date) -> list[Recorded]:
        found = await self._transactions.between_with_descriptors(user_id, start, end)
        return [
            Recorded(
                id=t.id,
                occurred_on=t.occurred_on,
                amount_minor=t.amount_minor,
                currency=t.currency,
                merchant_id=str(t.merchant_id),
                merchant_name=m.name,
                descriptor=d.descriptor if d is not None else None,
            )
            for t, m, d in found
        ]

    async def repeated(self, user_id: uuid.UUID, rows: list[ImportRow]) -> set[int]:
        """The `index` of each row that's already on record."""
        if not rows:
            return set()
        lines = [_line(r) for r in rows]
        days = [line.occurred_on for line in lines]
        recorded = await self._recorded(user_id, min(days), max(days))
        return {rows[position].index for position in repeated(lines, recorded)}

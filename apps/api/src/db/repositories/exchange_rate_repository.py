"""SQL for exchange rates."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.exchange_rate import ExchangeRate
from services.money import RateTable


class ExchangeRateRepository:
    """Reads and writes `exchange_rates`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def table_for(self, user_id: uuid.UUID) -> RateTable:
        """Every rate they have."""
        result = await self._session.execute(
            select(ExchangeRate).where(ExchangeRate.user_id == user_id)
        )
        table = RateTable()
        for row in result.scalars():
            table.put(row.currency, row.month, Decimal(row.per_usd))
        return table

    async def list_for(self, user_id: uuid.UUID) -> list[ExchangeRate]:
        """Their rates, oldest month first."""
        result = await self._session.execute(
            select(ExchangeRate)
            .where(ExchangeRate.user_id == user_id)
            .order_by(ExchangeRate.month, ExchangeRate.currency)
        )
        return list(result.scalars())

    async def put(self, user_id: uuid.UUID, month: date, currency: str, per_usd: Decimal) -> None:
        """Set a month's rate, replacing any earlier value."""
        statement = insert(ExchangeRate).values(
            user_id=user_id, month=month, currency=currency, per_usd=per_usd
        )
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[ExchangeRate.user_id, ExchangeRate.month, ExchangeRate.currency],
                set_={"per_usd": statement.excluded.per_usd},
            )
        )

"""Exchange rates a person's totals use."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.tables.exchange_rate import ExchangeRate
from db.tables.user import User
from services.errors import InvalidAmount, InvalidMonth, UnknownCurrency
from services.money import USD, month_start

_MAX_RATE = Decimal("1000000000")


class RateService:
    """Owns `exchange_rates`."""

    def __init__(
        self,
        repository: ExchangeRateRepository,
        currencies: tuple[str, ...],
        today: Callable[[], date],
    ) -> None:
        self._repository = repository
        self._currencies = currencies
        self._today = today

    async def list(self, user: User) -> list[ExchangeRate]:
        """Every rate they have."""
        return await self._repository.list_for(user.id)

    async def put(self, user: User, month: date, currency: str, per_usd: Decimal) -> None:
        """Set how many units of `currency` a dollar bought in `month`."""
        if currency not in self._currencies or currency == USD:
            raise UnknownCurrency(currency)
        if month_start(month) > month_start(self._today()):
            raise InvalidMonth(month.isoformat())
        if not Decimal(0) < per_usd < _MAX_RATE:
            raise InvalidAmount(str(per_usd))
        await self._repository.put(user.id, month_start(month), currency, per_usd)

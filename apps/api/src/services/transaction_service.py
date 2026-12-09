"""Purchases: list a month, add one by hand, change or delete one."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.transaction import Transaction
from db.tables.user import User
from services.category_service import CategoryService
from services.conversion import converted
from services.errors import (
    DateOutOfRange,
    InvalidAmount,
    MerchantNotFound,
    TransactionNotFound,
    UnknownCurrency,
)
from services.money import RateTable, month_start, shift_month, valid_amount
from services.payment_method_service import PaymentMethodService
from services.spending import CONFIRMED, category_of, trust_of

_OLDEST_YEARS = 10


@dataclass(frozen=True, slots=True)
class TransactionView:
    """A purchase as lists show it: filed, trusted and converted."""

    transaction: Transaction
    merchant: Merchant
    category: str
    trust: str
    value: int | None
    descriptor: str | None = None


@dataclass(frozen=True, slots=True)
class NewPurchase:
    # pylint: disable=too-many-instance-attributes
    """A purchase typed in by hand. Either `merchant_id` or `merchant_name`."""

    occurred_on: date
    amount_minor: int
    currency: str
    category: str
    merchant_id: uuid.UUID | None = None
    merchant_name: str | None = None
    payment_method_id: uuid.UUID | None = None
    note: str = ""


@dataclass(frozen=True, slots=True)
class PurchaseChanges:
    """Fields to change; None leaves one as it is."""

    occurred_on: date | None = None
    amount_minor: int | None = None
    currency: str | None = None
    category: str | None = None
    payment_method_id: uuid.UUID | None = None
    clear_payment_method: bool = False
    note: str | None = None


@dataclass(frozen=True, slots=True)
class BulkChanges:
    """What to set on many purchases at once; None leaves it as each one has it."""

    category: str | None = None
    payment_method_id: uuid.UUID | None = None
    clear_payment_method: bool = False


@dataclass(frozen=True, slots=True)
class MonthQuery:
    """Which purchases to list (`month` None: every month), and in which currency to show their
    value."""

    month: date | None
    currency: str
    category: str | None = None
    text: str = ""


class TransactionService:
    """Owns `transactions`."""

    def __init__(
        self,
        repositories: tuple[TransactionRepository, MerchantRepository, ExchangeRateRepository],
        services: tuple[PaymentMethodService, CategoryService],
        currencies: tuple[str, ...],
        today: Callable[[], date],
    ) -> None:
        self._transactions, self._merchants, self._rates = repositories
        self._payment_methods, self._categories = services
        self._currencies = currencies
        self._today = today

    def _view(
        self,
        transaction: Transaction,
        merchant: Merchant,
        currency: str,
        rates: RateTable,
        ask_below: int,
        descriptor: MerchantDescriptor | None = None,
    ) -> TransactionView:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        return TransactionView(
            transaction=transaction,
            merchant=merchant,
            category=category_of(transaction, merchant),
            trust="you" if transaction.source == "manual" else trust_of(merchant, ask_below),
            value=converted(transaction, currency, rates),
            descriptor=descriptor.descriptor if descriptor else None,
        )

    async def month(self, user: User, query: MonthQuery, ask_below: int) -> list[TransactionView]:
        """One month's purchases (or every one), newest first, filtered by category and text."""
        start = query.month or date.min
        end = shift_month(query.month, 1) - timedelta(days=1) if query.month else date.max
        rates = await self._rates.table_for(user.id)
        text = query.text.strip().lower()
        views = [
            self._view(t, m, query.currency, rates, ask_below, d)
            for t, m, d in await self._transactions.between_with_descriptors(user.id, start, end)
        ]
        return [
            v
            for v in views
            if (not query.category or v.category == query.category)
            and (not text or text in _searchable(v))
        ]

    def _check(self, occurred_on: date, amount_minor: int, currency: str) -> None:
        if currency not in self._currencies:
            raise UnknownCurrency(currency)
        if not valid_amount(amount_minor):
            raise InvalidAmount(str(amount_minor))
        today = self._today()
        if occurred_on > today or occurred_on < today.replace(year=today.year - _OLDEST_YEARS):
            raise DateOutOfRange(occurred_on.isoformat())

    async def _merchant_for(self, user: User, purchase: NewPurchase) -> Merchant:
        if purchase.merchant_id is not None:
            merchant = await self._merchants.get(user.id, purchase.merchant_id)
            if merchant is None:
                raise MerchantNotFound(str(purchase.merchant_id))
            return merchant
        name = (purchase.merchant_name or "").strip()
        found = await self._merchants.find_by_name(user.id, name)
        if found is not None:
            return found
        return await self._merchants.add(
            Merchant(
                user_id=user.id,
                name=name,
                category=purchase.category,
                status=CONFIRMED,
                confidence=100,
                reason="",
            )
        )

    async def add(self, user: User, purchase: NewPurchase, ask_below: int) -> TransactionView:
        """Record a purchase typed in by hand."""
        self._check(purchase.occurred_on, purchase.amount_minor, purchase.currency)
        await self._categories.check(user, purchase.category)
        method_id = await self._payment_methods.check(user, purchase.payment_method_id)
        merchant = await self._merchant_for(user, purchase)
        transaction = await self._transactions.add(
            Transaction(
                user_id=user.id,
                merchant_id=merchant.id,
                occurred_on=purchase.occurred_on,
                amount_minor=purchase.amount_minor,
                currency=purchase.currency,
                payment_method_id=method_id,
                category=None if purchase.category == merchant.category else purchase.category,
                note=purchase.note.strip(),
                source="manual",
            )
        )
        return self._view(
            transaction,
            merchant,
            user.main_currency,
            await self._rates.table_for(user.id),
            ask_below,
        )

    async def change(
        self, user: User, transaction_id: uuid.UUID, changes: PurchaseChanges, ask_below: int
    ) -> TransactionView:
        """Change one purchase."""
        transaction = await self._get(user, transaction_id)
        merchant = await self._merchants.get(user.id, transaction.merchant_id)
        assert merchant is not None  # the foreign key cascades
        self._check(
            changes.occurred_on or transaction.occurred_on,
            changes.amount_minor or transaction.amount_minor,
            changes.currency or transaction.currency,
        )
        if changes.category is not None:
            await self._categories.check(user, changes.category)
        self._apply(transaction, merchant, changes)
        if changes.payment_method_id is not None or changes.clear_payment_method:
            transaction.payment_method_id = await self._payment_methods.check(
                user, None if changes.clear_payment_method else changes.payment_method_id
            )
        await self._transactions.save(transaction)
        return self._view(
            transaction,
            merchant,
            user.main_currency,
            await self._rates.table_for(user.id),
            ask_below,
        )

    @staticmethod
    def _apply(transaction: Transaction, merchant: Merchant, changes: PurchaseChanges) -> None:
        if changes.occurred_on is not None:
            transaction.occurred_on = changes.occurred_on
        if changes.amount_minor is not None:
            transaction.amount_minor = changes.amount_minor
        if changes.currency is not None:
            transaction.currency = changes.currency
        if changes.note is not None:
            transaction.note = changes.note.strip()
        if changes.category is not None:
            category = changes.category
            same = category == merchant.category and merchant.status == CONFIRMED
            transaction.category = None if same else category

    async def change_many(
        self, user: User, transaction_ids: list[uuid.UUID], changes: BulkChanges
    ) -> int:
        """Set a category or a payment method on many purchases at once, each as change() would.
        All of them must be theirs, else TransactionNotFound and nothing changes."""
        found = await self._mine(user, transaction_ids)
        if changes.category is not None:
            await self._categories.check(user, changes.category)
        paying = changes.payment_method_id is not None or changes.clear_payment_method
        method = await self._payment_methods.check(user, changes.payment_method_id)
        for transaction, merchant in found:
            self._apply(transaction, merchant, PurchaseChanges(category=changes.category))
            if paying:
                transaction.payment_method_id = method
        await self._transactions.flush()
        return len(found)

    async def remove_many(self, user: User, transaction_ids: list[uuid.UUID]) -> int:
        """Delete many purchases at once. All of them must be theirs, else TransactionNotFound
        and nothing goes."""
        found = await self._mine(user, transaction_ids)
        return await self._transactions.delete_many(user.id, [t.id for t, _ in found])

    async def _mine(
        self, user: User, transaction_ids: list[uuid.UUID]
    ) -> list[tuple[Transaction, Merchant]]:
        unique = list(dict.fromkeys(transaction_ids))
        found = await self._transactions.many(user.id, unique)
        if len(found) != len(unique):
            missing = set(unique) - {t.id for t, _ in found}
            raise TransactionNotFound(str(next(iter(missing))))
        return found

    async def remove(self, user: User, transaction_id: uuid.UUID) -> None:
        """Delete one purchase."""
        await self._transactions.delete(await self._get(user, transaction_id))

    async def _get(self, user: User, transaction_id: uuid.UUID) -> Transaction:
        transaction = await self._transactions.get(user.id, transaction_id)
        if transaction is None:
            raise TransactionNotFound(str(transaction_id))
        return transaction

    async def available_months(self, user: User, limit: int) -> list[date]:
        """From the first purchase's month (at most `limit` back) to this month."""
        this_month = month_start(self._today())
        first = await self._transactions.first_day(user.id)
        start = max(month_start(first), shift_month(this_month, 1 - limit)) if first else this_month
        months, month = [], start
        while month <= this_month:
            months.append(month)
            month = shift_month(month, 1)
        return months


def _searchable(view: TransactionView) -> str:
    return " ".join(
        [view.merchant.name, view.descriptor or "", view.transaction.note, view.category]
    ).lower()

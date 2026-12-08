"""The demo account: six months of made-up Argentine spending, ending today.

Generated from resources/demo.json with a fixed seed, so every run makes the same purchases
relative to the day it runs. Refuses to run in production (cli.py).
"""

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_descriptor_repository import MerchantDescriptorRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.repositories.user_repository import UserRepository
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.merchant_rule import MerchantRule
from db.tables.payment_method import PaymentMethod
from db.tables.transaction import Transaction
from db.tables.user import User
from services.descriptor import descriptor_key
from services.money import month_start, shift_month

_DEMO = Path(__file__).resolve().parent.parent / "resources" / "demo.json"
_WEEKEND = (4, 5, 6)


def load_demo() -> dict[str, Any]:
    """resources/demo.json."""
    with open(_DEMO, encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True, slots=True)
class DemoRepositories:
    """What the seed writes."""

    users: UserRepository
    methods: PaymentMethodRepository
    merchants: MerchantRepository
    descriptors: MerchantDescriptorRepository
    transactions: TransactionRepository
    rates: ExchangeRateRepository
    rules: MerchantRuleRepository


@dataclass(frozen=True, slots=True)
class _DemoMerchant:
    """A merchant the seed made, its descriptors, and its line in demo.json."""

    merchant: Merchant
    descriptors: list[MerchantDescriptor]
    item: dict[str, Any]


@dataclass(frozen=True, slots=True)
class SeedResult:
    """What happened."""

    email: str
    created: bool
    purchases: int


class DemoSeedService:
    """Builds the demo account."""

    def __init__(self, repos: DemoRepositories, today: Callable[[], date]) -> None:
        self._repos = repos
        self._today = today
        self._data = load_demo()

    async def reset(self) -> None:
        """Delete the demo account and everything in it."""
        user = await self._repos.users.get_by_email(self._data["email"])
        if user is not None:
            await self._repos.users.delete(user)

    async def seed(self) -> SeedResult:
        """Create the account with its history, unless it exists."""
        existing = await self._repos.users.get_by_email(self._data["email"])
        if existing is not None:
            return SeedResult(existing.email, False, 0)
        user = await self._repos.users.add(
            User(
                email=self._data["email"],
                google_sub=None,
                **self._data["profile"],
                rate_kind="official",
            )
        )
        methods = await self._add_methods(user)
        merchants = await self._add_merchants(user)
        await self._add_rates(user)
        for text in self._data["rules"]:
            await self._repos.rules.add(MerchantRule(user_id=user.id, text=text))
        count = await self._add_purchases(user, merchants, methods)
        return SeedResult(user.email, True, count)

    async def _add_methods(self, user: User) -> dict[str, PaymentMethod]:
        out = {}
        for item in self._data["payment_methods"]:
            out[item["name"]] = await self._repos.methods.add(
                PaymentMethod(user_id=user.id, name=item["name"], kind=item["kind"])
            )
        return out

    async def _add_merchants(self, user: User) -> list[_DemoMerchant]:
        out = []
        for item in self._data["merchants"]:
            merchant = await self._repos.merchants.add(
                Merchant(
                    user_id=user.id,
                    name=item["name"],
                    category=item["category"],
                    status=item["status"],
                    confidence=item["confidence"],
                    reason=item.get("reason", ""),
                    emoji=item.get("emoji"),
                )
            )
            descriptors = [
                await self._repos.descriptors.add(
                    MerchantDescriptor(
                        user_id=user.id,
                        merchant_id=merchant.id,
                        descriptor=text,
                        descriptor_key=descriptor_key(text),
                    )
                )
                for text in item["descriptors"]
            ]
            out.append(_DemoMerchant(merchant, descriptors, item))
        return out

    def _months(self) -> list[date]:
        this_month = month_start(self._today())
        return [shift_month(this_month, -k) for k in range(self._data["months"])]

    async def _add_rates(self, user: User) -> None:
        change = 1 + self._data["rate_monthly_change_pct"] / 100
        for back, month in enumerate(self._months()):
            per_usd = Decimal(round(self._data["rate_this_month"] / change**back))
            await self._repos.rates.put(user.id, month, "ARS", per_usd)

    async def _add_purchases(
        self,
        user: User,
        merchants: list["_DemoMerchant"],
        methods: dict[str, PaymentMethod],
    ) -> int:
        rng = random.Random(self._data["seed"])
        today = self._today()
        day = self._months()[-1]
        season = {m: 0.85 + 0.35 * rng.random() for m in self._months()}
        count = 0
        while day <= today:
            busy = (1.4 if day.weekday() in _WEEKEND else 0.82) * season[month_start(day)]
            for demo in merchants:
                item = demo.item
                amount = _amount_on(day, item, rng, busy)
                if amount is None:
                    continue
                descriptor = rng.choice(demo.descriptors) if demo.descriptors else None
                await self._repos.transactions.add(
                    Transaction(
                        user_id=user.id,
                        merchant_id=demo.merchant.id,
                        descriptor_id=descriptor.id if descriptor else None,
                        occurred_on=day,
                        amount_minor=amount,
                        currency=item.get("currency", "ARS"),
                        payment_method_id=_method_for(item, methods, rng).id,
                        category=None,
                        note="",
                        source="demo" if demo.descriptors else "manual",
                    )
                )
                count += 1
            day += timedelta(days=1)
        return count


def _to_minor(value: float, currency: str) -> int:
    """Whole pesos rounded to ten; dollars to the cent."""
    if currency == "USD":
        return round(value * 100)
    return round(value / 10) * 1000


def _amount_on(day: date, item: dict[str, Any], rng: random.Random, busy: float) -> int | None:
    pattern = item["pattern"]
    currency = item.get("currency", "ARS")
    if "day" in pattern:
        if day.day != pattern["day"]:
            return None
        if "amount" in pattern:
            return _to_minor(pattern["amount"], currency)
        return _to_minor(
            pattern["low"] + rng.random() * (pattern["high"] - pattern["low"]), currency
        )
    if rng.random() >= pattern["per_month"] / 30 * busy:
        return None
    spread = rng.random() ** 1.7 * (pattern["high"] - pattern["low"])
    return _to_minor(pattern["low"] + spread, currency)


def _method_for(
    item: dict[str, Any], methods: dict[str, PaymentMethod], rng: random.Random
) -> PaymentMethod:
    if "paid_with" in item:
        return methods[item["paid_with"]]
    if item.get("currency") == "USD" or rng.random() < 0.6:
        return methods["Visa Galicia"]
    return methods["Mastercard BBVA"]

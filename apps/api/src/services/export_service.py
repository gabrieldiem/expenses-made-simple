"""Download my data: everything a person has, as JSON (versioned) or their purchases as CSV."""

import csv
import io
from collections.abc import Callable
from datetime import datetime
from typing import Any

from db.repositories.exchange_rate_repository import ExchangeRateRepository
from db.repositories.merchant_repository import MerchantRepository
from db.repositories.merchant_rule_repository import MerchantRuleRepository
from db.repositories.payment_method_repository import PaymentMethodRepository
from db.repositories.transaction_repository import TransactionRepository
from db.tables.user import User
from services.spending import category_of

FORMAT = "expense-simple-export"
VERSION = 1


class ExportService:
    """Reads, never writes."""

    def __init__(
        self,
        repositories: tuple[
            TransactionRepository,
            MerchantRepository,
            PaymentMethodRepository,
            ExchangeRateRepository,
            MerchantRuleRepository,
        ],
        now: Callable[[], datetime],
    ) -> None:
        self._transactions, self._merchants, self._methods, self._rates, self._rules = repositories
        self._now = now

    async def as_json(self, user: User) -> dict[str, Any]:
        """Everything, with a format and version so the shape can change safely."""
        methods = {m.id: m.name for m in await self._methods.list_for(user.id)}
        return {
            "format": FORMAT,
            "version": VERSION,
            "exported_at": self._now().isoformat(),
            "profile": {
                "email": user.email,
                "display_name": user.display_name,
                "language": user.language,
                "main_currency": user.main_currency,
                "city": user.city,
                "statement_language": user.statement_language,
                "banks": user.banks,
                "about": user.about,
            },
            "payment_methods": [{"name": name} for name in methods.values()],
            "merchants": [
                {
                    "descriptor": m.descriptor,
                    "name": m.name,
                    "category": m.category,
                    "status": m.status,
                    "confidence": m.confidence,
                }
                for m in await self._merchants.list_for(user.id)
            ],
            "transactions": [
                {
                    "date": t.occurred_on.isoformat(),
                    "merchant": m.name,
                    "descriptor": m.descriptor,
                    "category": category_of(t, m),
                    "currency": t.currency,
                    "amount_minor": t.amount_minor,
                    "paid_with": methods.get(t.payment_method_id) if t.payment_method_id else None,
                    "note": t.note,
                    "source": t.source,
                }
                for t, m in await self._transactions.all_for(user.id)
            ],
            "exchange_rates": [
                {"month": r.month.isoformat(), "currency": r.currency, "per_usd": str(r.per_usd)}
                for r in await self._rates.list_for(user.id)
            ],
            "rules": [r.text for r in await self._rules.list_for(user.id)],
        }

    async def as_csv(self, user: User) -> str:
        """One line per purchase, amounts in major units with a dot."""
        methods = {m.id: m.name for m in await self._methods.list_for(user.id)}
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "date",
                "merchant",
                "descriptor",
                "category",
                "currency",
                "amount",
                "paid_with",
                "note",
            ]
        )
        for t, m in await self._transactions.all_for(user.id):
            writer.writerow(
                [
                    t.occurred_on.isoformat(),
                    m.name,
                    m.descriptor or "",
                    category_of(t, m),
                    t.currency,
                    f"{t.amount_minor / 100:.2f}",
                    methods.get(t.payment_method_id, "") if t.payment_method_id else "",
                    t.note,
                ]
            )
        return out.getvalue()

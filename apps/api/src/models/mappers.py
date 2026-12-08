"""Domain objects → API responses."""

from db.tables.merchant_rule import MerchantRule
from db.tables.payment_method import PaymentMethod
from db.tables.statement_import import StatementImport
from db.tables.user import User
from models.imports import ImportResponse, ImportRowResponse, ImportSummaryResponse
from models.me import MeResponse
from models.merchants import MerchantResponse
from models.payment_methods import PaymentMethodResponse
from models.ai import RuleResponse
from models.transactions import MerchantRef, TransactionResponse
from services.merchant_service import MerchantEntry
from services.transaction_service import TransactionView


def to_me(user: User) -> MeResponse:
    """The profile."""
    return MeResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        language=user.language,  # type: ignore[arg-type]
        main_currency=user.main_currency,
        city=user.city,
        statement_language=user.statement_language,
        banks=user.banks,
        about=user.about,
        rate_kind=user.rate_kind,  # type: ignore[arg-type]
    )


def to_payment_method(method: PaymentMethod) -> PaymentMethodResponse:
    """A card, account or cash."""
    return PaymentMethodResponse(id=str(method.id), name=method.name, kind=method.kind)


def to_transaction(view: TransactionView) -> TransactionResponse:
    """A purchase in a list."""
    t, m = view.transaction, view.merchant
    return TransactionResponse(
        id=str(t.id),
        occurred_on=t.occurred_on,
        amount_minor=t.amount_minor,
        currency=t.currency,
        value=view.value,
        merchant=MerchantRef(
            id=str(m.id),
            name=m.name,
            descriptor=m.descriptor,
            status=m.status,
            confidence=m.confidence,
        ),
        category=view.category,
        trust=view.trust,  # type: ignore[arg-type]
        payment_method_id=str(t.payment_method_id) if t.payment_method_id else None,
        note=t.note,
        source=t.source,
    )


def to_merchant(entry: MerchantEntry) -> MerchantResponse:
    """A merchant in memory."""
    m = entry.merchant
    return MerchantResponse(
        id=str(m.id),
        descriptor=m.descriptor,
        name=m.name,
        category=m.category,
        status=m.status,
        confidence=m.confidence,
        reason=m.reason,
        purchases=entry.purchases,
        total=entry.total,
        trust=entry.trust,  # type: ignore[arg-type]
        needs_review=entry.needs_review,
    )


def to_import(item: StatementImport) -> ImportResponse:
    """An import with its rows."""
    return ImportResponse(
        id=str(item.id),
        file_name=item.file_name,
        media_type=item.media_type,
        size_bytes=item.size_bytes,
        status=item.status,  # type: ignore[arg-type]
        error_code=item.error_code,
        markdown=item.markdown,
        rows=[ImportRowResponse.model_validate(row) for row in item.rows],
        added_count=item.added_count,
        reading_model=item.reading_model,
        created_at=item.created_at,
        finished_at=item.finished_at,
    )


def to_import_summary(item: StatementImport) -> ImportSummaryResponse:
    """An import in a list."""
    return ImportSummaryResponse(
        id=str(item.id),
        file_name=item.file_name,
        status=item.status,
        rows=len(item.rows),
        added_count=item.added_count,
        created_at=item.created_at,
    )


def to_rule(rule: MerchantRule) -> RuleResponse:
    """A rule."""
    return RuleResponse(id=str(rule.id), text=rule.text)

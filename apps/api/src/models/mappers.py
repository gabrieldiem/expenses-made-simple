"""Domain objects → API responses."""

from decimal import Decimal

from db.tables.merchant_rule import MerchantRule
from db.tables.payment_method import PaymentMethod
from db.tables.user import User
from models.ai import RuleResponse, UsageTotalsResponse
from models.imports import (
    ActionResponse,
    AssistantResponse,
    ImportResponse,
    ImportRowResponse,
    ImportSummaryResponse,
    ImportUsageResponse,
    InferenceResponse,
    InstallmentResponse,
    ProposalResponse,
    QuestionResponse,
    SeenBeforeResponse,
    TurnResponse,
)
from models.me import MeResponse
from models.merchants import DescriptorResponse, MerchantResponse
from models.payment_methods import PaymentMethodResponse
from models.transactions import MerchantRef, TransactionResponse
from services.merchant_service import MerchantEntry
from services.import_types import ImportRow
from services.assistant_types import Proposal
from services.inference import Inference
from services.pending_imports import PendingImport
from services.transaction_service import TransactionView
from services.usage_service import UsageTotals


def money_text(amount: Decimal) -> str:
    """A dollar amount with enough decimals for fractions of a cent: `0.00123400`."""
    return f"{amount.quantize(Decimal('0.00000001'))}"


def to_inference(inference: Inference) -> InferenceResponse:
    """One AI call made for an import, word for word."""
    trace = inference.trace
    return InferenceResponse(
        job=inference.job,
        model=inference.model,
        answered_by=trace.model if trace else None,
        effort=inference.effort,
        max_tokens=inference.max_tokens,
        key_source=inference.key_source,
        at=inference.at,
        duration_ms=trace.duration_ms if trace else None,
        input_tokens=inference.usage.input_tokens,
        output_tokens=inference.usage.output_tokens,
        cached_tokens=trace.cached_tokens if trace else None,
        cost_usd=money_text(inference.cost_usd),
        stop_reason=trace.stop_reason if trace else None,
        request_id=trace.request_id if trace else None,
        request=trace.request if trace else None,
        response=trace.response if trace else None,
    )


def to_me(user: User, is_admin: bool = False) -> MeResponse:
    """The profile, and whether they see the backoffice."""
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
        number_format=user.number_format,  # type: ignore[arg-type]
        is_admin=is_admin,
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
            status=m.status,
            confidence=m.confidence,
            emoji=m.emoji,
            logo_version=m.logo_version,
        ),
        descriptor=view.descriptor,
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
        name=m.name,
        category=m.category,
        status=m.status,
        confidence=m.confidence,
        reason=m.reason,
        emoji=m.emoji,
        logo_version=m.logo_version,
        descriptors=[
            DescriptorResponse(id=str(d.id), descriptor=d.descriptor) for d in entry.descriptors
        ],
        purchases=entry.purchases,
        total=entry.total,
        trust=entry.trust,  # type: ignore[arg-type]
        needs_review=entry.needs_review,
    )


def _installment(row: ImportRow) -> InstallmentResponse | None:
    """Which installment, and about what the whole purchase comes to: the api does the sum."""
    if row.installment_number is None or row.installment_count is None:
        return None
    return InstallmentResponse(
        number=row.installment_number,
        count=row.installment_count,
        left=row.installment_count - row.installment_number,
        total_minor=row.amount_minor * row.installment_count,
    )


def _seen(item: PendingImport) -> SeenBeforeResponse | None:
    seen = item.seen
    if seen is None:
        return None
    return SeenBeforeResponse(
        kind=seen.kind,  # type: ignore[arg-type]
        file_name=seen.file_name,
        lines=seen.lines,
    )


def to_import(item: PendingImport) -> ImportResponse:
    """An import with its rows."""
    return ImportResponse(
        id=str(item.id),
        file_name=item.file_name,
        media_type=item.media_type,
        size_bytes=item.size_bytes,
        status=item.status,  # type: ignore[arg-type]
        error_code=item.error_code,
        notice=item.notice,
        how=item.how,  # type: ignore[arg-type]
        model=item.model,
        markdown=item.markdown,
        card=item.card,
        payment_method_id=item.payment_method_id,
        assistant=_assistant(item),
        seen_before=_seen(item),
        rows=[
            ImportRowResponse(
                index=r.index,
                occurred_on=r.occurred_on,  # type: ignore[arg-type]
                descriptor=r.descriptor,
                currency=r.currency,
                amount_minor=r.amount_minor,
                match=r.match,  # type: ignore[arg-type]
                merchant_id=r.merchant_id,
                name=r.name,
                category=r.category,
                confidence=r.confidence,
                reason=r.reason,
                kind=r.kind,  # type: ignore[arg-type]
                installment=_installment(r),
                included=r.included,
                note=r.note,
            )
            for r in item.rows
        ],
        skipped=dict(item.skipped),
        added_count=item.added_count,
        usage=ImportUsageResponse(
            input_tokens=item.input_tokens,
            output_tokens=item.output_tokens,
            cost_usd=money_text(item.cost_usd),
        ),
        created_at=item.created_at,
        finished_at=item.finished_at,
    )


def _assistant(item: PendingImport) -> AssistantResponse:
    conversation = item.assistant
    return AssistantResponse(
        busy=conversation.busy,
        notice=conversation.notice,
        turns=[
            TurnResponse(
                role=t.role,  # type: ignore[arg-type]
                text=t.text,
                proposal=_proposal(t.proposal) if t.proposal else None,
            )
            for t in conversation.turns
        ],
    )


def _proposal(proposal: Proposal) -> ProposalResponse:
    return ProposalResponse(
        id=proposal.id,
        state=proposal.state,  # type: ignore[arg-type]
        actions=[
            ActionResponse(
                id=a.id,
                type=a.type,
                rows=a.rows,
                value=a.value,
                detail=a.detail,
                why=a.why,
                state=a.state,  # type: ignore[arg-type]
            )
            for a in proposal.actions
        ],
        questions=[
            QuestionResponse(id=q.id, text=q.text, options=list(q.options))
            for q in proposal.questions
        ],
    )


def to_import_summary(item: PendingImport) -> ImportSummaryResponse:
    """An import in a list."""
    return ImportSummaryResponse(
        id=str(item.id),
        file_name=item.file_name,
        status=item.status,
        rows=len(item.rows),
        added_count=item.added_count,
        created_at=item.created_at,
    )


def to_totals(totals: UsageTotals) -> UsageTotalsResponse:
    """Usage added up."""
    return UsageTotalsResponse(
        input_tokens=totals.input_tokens,
        output_tokens=totals.output_tokens,
        cost_usd=money_text(totals.cost_usd),
        calls=totals.calls,
    )


def to_rule(rule: MerchantRule) -> RuleResponse:
    """A rule."""
    return RuleResponse(id=str(rule.id), text=rule.text)

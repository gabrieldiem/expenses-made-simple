"""One AI call made for an import, as the nerd view shows it."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from services.ai_types import AiCall, Trace, Usage


@dataclass(frozen=True, slots=True)
class Inference:
    # pylint: disable=too-many-instance-attributes
    """What was asked of which model, with whose key, what it cost, and word for word what was
    sent and answered (`trace`; None from a gateway that doesn't give one). It lives with the
    pending import and goes when the import does: never logged or stored."""

    job: str
    model: str
    effort: str
    max_tokens: int
    key_source: str
    at: datetime
    usage: Usage
    cost_usd: Decimal
    trace: Trace | None


def inference_of(
    job: str,
    call: AiCall,
    key_source: str,
    outcome: tuple[Usage, Trace | None, Decimal],
    at: datetime,
) -> Inference:
    """An Inference from the call that was made and what came of it: (usage, trace, cost)."""
    usage, trace, cost = outcome
    return Inference(
        job=job,
        model=call.model,
        effort=call.effort,
        max_tokens=call.max_tokens,
        key_source=key_source,
        at=at,
        usage=usage,
        cost_usd=cost,
        trace=trace,
    )

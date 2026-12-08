"""The prompts sent to the AI, built from the person's profile, rules and merchant memory.

Each prompt is a list of segments; a segment marked `personal` came from the person (their
profile, a rule, a merchant they confirmed). The settings page shows the same segments, so what
people see is exactly what the model gets.
"""

from dataclasses import dataclass
from typing import Any

from services.catalog import category_ids


@dataclass(frozen=True, slots=True)
class Segment:
    """A piece of a prompt. `personal`: it came from the person's settings or memory."""

    text: str
    personal: bool = False


@dataclass(frozen=True, slots=True)
class ProfileFacts:
    """What the prompts say about the person."""

    name: str
    city: str
    statement_language: str
    banks: str
    about: str
    language: str
    main_currency: str
    other_currencies: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class KnownMerchant:
    """A merchant the person confirmed: descriptor, name and category id."""

    descriptor: str
    name: str
    category: str


_LANGUAGE_NAMES = {"en": "English", "es": "Spanish"}


def render(segments: list[Segment]) -> str:
    """The prompt as the model gets it."""
    return "".join(s.text for s in segments)


def _p(text: str) -> Segment:
    return Segment(text)


def _you(text: str) -> Segment:
    return Segment(text, personal=True)


def _line(label: str, value: str) -> list[Segment]:
    return [_p(f"- {label}: "), _you(value), _p("\n")] if value.strip() else []


# The prompt is prose: one line per paragraph reads better to the model than wrapped lines.
# pylint: disable=line-too-long
_READING_RULES = """You transcribe card statements, bank exports and receipts into one table. You copy what is printed. You don't interpret, add up, round or correct anything.

Answer with only this markdown table, this exact header, and nothing before or after it:
| Date | Description | Cur | Amount | Kind |

Columns:
- Date: dd/mm/yyyy. When a line has no year, take it from the statement's period or closing date: on a statement that closes in January, December lines belong to the year before.
- Description: exactly as printed, with codes, asterisks, branch and terminal numbers. Keep installment marks such as C.03/06 or CUOTA 3/6.
- Cur: the three-letter code of the currency the amount is in. On statements with a pesos column and a dollars column, it's the column's currency (ARS or USD).
- Amount: as printed, with its own thousands and decimal separators. Credits and refunds get a minus sign.
- Kind: purchase, installment, refund, payment, fee or tax.
  - installment: one part of a purchase paid in parts (C.03/06, CUOTA 3/6).
  - payment: what the holder paid towards the card (SU PAGO, PAGO EN PESOS).
  - fee: interest, maintenance, renewal and other charges from the bank itself.
  - tax: stamp tax (IMPUESTO DE SELLOS), VAT (IVA), perceptions (PERCEPCION, DB.RG) and the like.

- One row per charge, in the order printed, for every card and holder on the statement.
- Leave out balances, totals, limits, minimum payments and interest rates entirely.
- If a cell can't be read, write ??? in it. Never guess a digit.

Example of the shape (not real data):
| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 03/11/2026 | MERPAGO*VERDULERIALUIS | ARS | 12.400,00 | purchase |
| 05/11/2026 | ZARA ALTO PALERMO C.02/06 | ARS | 31.666,67 | installment |
| 08/11/2026 | AMZN Mktp US*2K4L87QZ1 | USD | 42,99 | purchase |
| 10/11/2026 | SU PAGO EN PESOS | ARS | -350.000,00 | payment |
| 10/11/2026 | IMPUESTO DE SELLOS | ARS | 1.234,50 | tax |

About these statements:
"""
# pylint: enable=line-too-long


def reading_prompt(facts: ProfileFacts) -> list[Segment]:
    """For the reading model: copy, don't interpret. The column contract is fixed (tabular.py
    reads it); what the person told the app helps with dates, languages and currencies."""
    others = ", ".join(facts.other_currencies)
    return [
        _p(_READING_RULES),
        *_line("Language", facts.statement_language),
        *_line("Issued in", facts.city),
        *_line("Cards", facts.banks),
        _p("- Main currency: "),
        _you(facts.main_currency),
        _p(". Other currencies that may appear: "),
        _you(others),
        _p("."),
    ]


def merchant_prompt(
    facts: ProfileFacts, rules: list[str], known: list[KnownMerchant], ask_below: int
) -> list[Segment]:
    """For the merchant model: what each descriptor is, with everything the person taught it."""
    language = _LANGUAGE_NAMES.get(facts.language, "English")
    segments = [
        _p("You identify merchants from card statement descriptors for "),
        _you(facts.name or "someone"),
        *([_p(", who lives in "), _you(facts.city)] if facts.city.strip() else []),
        _p(".\n\n"),
        *(
            [_p("About them:\n"), _you(facts.about.strip()), _p("\n\n")]
            if facts.about.strip()
            else []
        ),
        _p(
            "For each descriptor you are given, return:\n"
            "- merchant: the name a person would recognize\n"
            f"- category: one of {', '.join(category_ids())}\n"
            "- confidence: 0 to 100\n"
            "- reason: one short sentence in "
        ),
        _you(language),
        _p(".\n\nIf you are less than "),
        _you(f"{ask_below}%"),
        _p(
            " sure, use the reason to say what you would need to know instead of guessing. "
            "A wrong category is worse than a question.\n\nRules they gave you:\n"
        ),
    ]
    segments += [s for rule in rules for s in (_p("- "), _you(rule), _p("\n"))] or [
        _p("- (none yet)\n")
    ]
    segments.append(
        _p(
            "\nMerchants they already confirmed. Reuse these names, and treat close variants of "
            "the same descriptor as the same merchant:\n"
        )
    )
    for merchant in known:
        segments += [
            _p("- "),
            _you(f"{merchant.descriptor} → {merchant.name} ({merchant.category})"),
            _p("\n"),
        ]
    if not known:
        segments.append(_p("- (none yet)\n"))
    return segments


def descriptors_message(descriptors: list[str]) -> str:
    """The user turn of the merchant request."""
    return "Descriptors:\n" + "\n".join(f"- {d}" for d in descriptors)


def merchant_guess_schema(categories: list[str]) -> dict[str, Any]:
    """The JSON the merchant model must answer with: one guess per descriptor, its category one
    of `categories`. Part of what the model is told, so it lives with the prompts."""
    guess = {
        "type": "object",
        "properties": {
            "descriptor": {"type": "string"},
            "merchant": {"type": "string"},
            "category": {"type": "string", "enum": categories},
            "confidence": {"type": "integer"},
            "reason": {"type": "string"},
        },
        "required": ["descriptor", "merchant", "category", "confidence", "reason"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"guesses": {"type": "array", "items": guess}},
        "required": ["guesses"],
        "additionalProperties": False,
    }

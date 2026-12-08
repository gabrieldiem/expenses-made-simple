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
class CategoryOption:
    """A category the model may pick: its id, and the person's name for one they made."""

    id: str
    name: str | None = None


def _built_in_options() -> list[CategoryOption]:
    return [CategoryOption(c) for c in category_ids()]


def category_segments(categories: list[CategoryOption]) -> list[Segment]:
    """The ids the model must choose from, comma-separated. A category the person made goes
    with its name, which is theirs."""
    segments: list[Segment] = []
    for i, option in enumerate(categories):
        if i:
            segments.append(_p(", "))
        if option.name is None:
            segments.append(_p(option.id))
        else:
            segments += [_p(f"{option.id} ("), _you(option.name), _p(")")]
    return segments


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
_READING_RULES = """You copy the transactions on card statements, bank exports and receipts into one table. You copy what is printed. You don't add up, round or correct anything.

Answer with exactly two things, and nothing before, between or after them:
1. One line saying which card the statement is for: `Card: ` and then the card network, the issuing bank and the last four digits of the card number as printed (for example `Card: Visa Banco Galicia ending 4821`). Write `Card: unknown` when the file doesn't say.
2. This markdown table, with this exact header:
| Date | Description | Cur | Amount | Kind |

Which lines to copy:
- A transaction is one dated line in the statement's list of movements, usually under a heading such as Transactions, Activity, Detalle de consumos or Movimientos: a purchase, an installment, a payment, a refund, a fee or a tax.
- Copy every one of them, in the order printed, for every card, holder and statement in the file. One file may hold several statements.
- Copy nothing else. Not account summaries, previous or new balances, totals or subtotals, credit lines, available credit, minimum payments, due dates, interest-rate tables, rewards points, payment coupons, addresses or column headings, even when they show a date or an amount.
- A receipt is one transaction: its date, the merchant's name and its total.

Columns:
- Date: always YYYY-MM-DD. First work out how this statement writes dates. US statements put the month first (1/12 is January 12, 01/16/06 is January 16, 2006); Argentine statements and most others put the day first (03/11 is November 3, 05-Dic-25 is December 5, 2025). Decide from the statement's country, language, currency and its closing date or period, and check that every date falls inside that period. When a line has no year, take it from the period or closing date: on a statement that closes in January, December lines belong to the year before. When a line shows two dates, use the transaction date, not the posting date.
- Description: exactly as printed, with codes, asterisks, branch and terminal numbers, on one line even when it wraps. Keep installment marks such as C.03/06 or CUOTA 3/6. Leave out reference numbers printed in a column of their own.
- Cur: the three-letter code of the currency the amount is in. On statements with a pesos column and a dollars column, it's the column's currency (ARS or USD).
- Amount: the number as printed, with its own thousands and decimal separators and no currency symbol. Read each number under its own column heading. When charges (Charges, Debits, Débitos, Cargos) and credits (Credits, Payments, Créditos) are printed in separate columns, charges are positive and credits get a minus sign. Payments, credits and refunds always get a minus sign, even when printed without one.
- Kind: purchase, installment, refund, payment, fee or tax.
  - installment: one part of a purchase paid in parts (C.03/06, CUOTA 3/6).
  - payment: what the holder paid towards the card (SU PAGO, PAGO EN PESOS, PAYMENT THANK YOU).
  - fee: interest, maintenance, renewal and other charges from the bank itself.
  - tax: stamp tax (IMPUESTO DE SELLOS), VAT (IVA), perceptions (PERCEPCION, DB.RG) and the like.
- If a cell can't be read, write ??? in it. Never guess a digit.

Example of the shape (not real data):
Card: Visa Banco Galicia ending 4821

| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 2026-11-03 | MERPAGO*VERDULERIALUIS | ARS | 12.400,00 | purchase |
| 2026-11-05 | ZARA ALTO PALERMO C.02/06 | ARS | 31.666,67 | installment |
| 2026-11-08 | AMZN Mktp US*2K4L87QZ1 | USD | 42,99 | purchase |
| 2026-11-10 | SU PAGO EN PESOS | ARS | -350.000,00 | payment |
| 2026-11-10 | IMPUESTO DE SELLOS | ARS | 1.234,50 | tax |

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
    facts: ProfileFacts,
    rules: list[str],
    known: list[KnownMerchant],
    ask_below: int,
    categories: list[CategoryOption] | None = None,
) -> list[Segment]:
    """For the merchant model: what each descriptor is, with everything the person taught it.
    `categories`: the built-in ones and theirs (the built-in ones when not given)."""
    language = _LANGUAGE_NAMES.get(facts.language, "English")
    options = categories if categories is not None else _built_in_options()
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
            "- category: one of "
        ),
        *category_segments(options),
        _p("\n- confidence: 0 to 100\n- reason: one short sentence in "),
        _you(language),
        _p(".\n\nIf you are less than "),
        _you(f"{ask_below}%"),
        _p(
            " sure, use the reason to say what you would need to know instead of guessing. "
            "A wrong category is worse than a question.\n\n"
            "The category is about what was bought on that line, so lines of one merchant can "
            "differ. Delivery apps (PEDIDOSYA*, RAPPI*): the merchant is the app, and the "
            "category follows the order: a market or supermarket order (MARKET, SUPER) is "
            "groceries; a restaurant, food or a tip (PROPINA) is dining; a membership (PLUS) is "
            "subscriptions; a service charge (EXTRA) goes with the orders around it. Payment "
            "processors (MERPAGO*, DLO*): the merchant is the shop or service after the "
            "asterisk.\n\nRules they gave you:\n"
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


def note_segments(note: str) -> list[Segment]:
    """What the person said about the last result, for the model to take into account. It's
    theirs, so it's marked personal in the preview."""
    if not note.strip():
        return []
    return [
        _p("\n\nThe person reviewing this statement says about the last result:\n"),
        _you(note.strip()),
        _p(
            "\nApply it only to the lines it is about. Every other line keeps the merchant and "
            "category you would give it without the note, and everything above still holds.\n"
        ),
    ]

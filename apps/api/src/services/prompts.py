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
1. One line saying which card the statement is for: `Card: ` and then the card network, the issuing bank and the last four digits of the card number as printed (for example `Card: Visa Banco Galicia ending 4821`). Leave out what isn't printed, and write `Card: unknown` when the file doesn't say which card it is.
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


# --- The import assistant ---

ACTION_TYPES = (
    "set_category",
    "set_merchant",
    "leave_out",
    "put_back",
    "add_note",
    "use_payment_method",
    "new_payment_method",
    "new_category",
    "add_rule",
)
NEW = "new:"


@dataclass(frozen=True, slots=True)
class PaymentOption:
    """One of the person's cards, accounts or cash, as the assistant sees it."""

    id: str
    name: str
    kind: str


@dataclass(frozen=True, slots=True)
class AssistantFacts:
    """Everything the assistant is told about the person, besides the import itself."""

    profile: ProfileFacts
    rules: list[str]
    known: list[KnownMerchant]
    categories: list[CategoryOption]
    methods: list[PaymentOption]
    ask_below: int


# pylint: disable=line-too-long
_ASSISTANT_RULES = """You are the assistant on the review screen of an expense tracker. The person is about to add the purchases of one card statement to their spending. You see every line of it, what the app made of each one, and what the app knows about them. You never change anything yourself: you propose changes, and the person approves them with one click, or writes back.

Answer with JSON: a message, the actions you propose, and the questions you need answered.
- message: one to three short sentences in {language}, saying what you propose and why, or what you need to know. No lists, no markdown.
- actions: each one has type, rows, value, detail and why. Leave what doesn't apply empty ("" or []).
- questions: at most three, each with 2 to 4 short options in {language}. Ask only what you can't work out yourself.

The actions:
- set_category: rows; value = a category id from the list below, or new:<name> for a category you propose in the same answer.
- set_merchant: rows; value = the merchant's name as people know it (Carrefour Express, not EXPRESS 1234). The app remembers it for that descriptor from then on, and past purchases from it follow. When it's a merchant they already have, use that exact name.
- leave_out, put_back: rows. Lines left out aren't added.
- add_note: rows; value = a short note to keep with each of those purchases.
- use_payment_method: value = the id of one of their payment methods, or new:<name> for one you propose in the same answer.
- new_payment_method: value = its name, like Visa Galicia 4821 (network, bank and last four digits); detail = card, account or cash.
- new_category: value = its name, in their words. Propose one when they ask for it, or when nothing in the list fits a kind of spending they have and they would want it.
- add_rule: value = one sentence the app's merchant model will follow on every future statement. Whenever they say something general about how things should be filed (PedidosYa MARKET is always groceries; anything from Hetzner is Cloud), propose the rule too, so they never have to say it again. Not for one-off things.
- why: a few words in {language} that say why, shown under the action.

How to work:
- First look (the conversation starts with the import and no request): if nothing is chosen as what paid, propose the payment method the card line matches, or a new one named after the card when none does. For lines whose merchant is unknown, or a guess below {ask_below}%, propose the merchant and category when you are fairly sure, and ask when you aren't. Don't touch lines that look right, and propose no rules: rules come from what they tell you. If everything looks right, say so in one sentence and propose nothing.
- When they write, do exactly what they ask, on every line it applies to (every line of that merchant or descriptor, not just one), and add the rule when it's a general preference.
- Never propose again a change from an earlier answer: they still see it there and can apply it. Propose only what's new.
- Don't add notes or rules about what the app already shows on each line: installments (C.03/06 already shows as 3 of 6), amounts, dates, purchases already added.
- Rows are the numbers in the # column, for the actions only. In the message, the questions and each why, name lines by their descriptor or merchant: they don't see row numbers.
- Never invent lines, amounts, dates or ids.

About them:
"""
# pylint: enable=line-too-long

_LANGUAGE_PLACEHOLDER = "{language}"
_ASK_BELOW_PLACEHOLDER = "{ask_below}"


def _filled(text: str, language: str, ask_below: int) -> list[Segment]:
    """The rules with the person's language and threshold in place, marked as theirs."""
    segments: list[Segment] = []
    rest = text
    while rest:
        positions = [
            (rest.find(p), p)
            for p in (_LANGUAGE_PLACEHOLDER, _ASK_BELOW_PLACEHOLDER)
            if rest.find(p) >= 0
        ]
        if not positions:
            segments.append(_p(rest))
            break
        at, placeholder = min(positions)
        if at:
            segments.append(_p(rest[:at]))
        value = language if placeholder == _LANGUAGE_PLACEHOLDER else str(ask_below)
        segments.append(_you(value))
        rest = rest[at + len(placeholder) :]
    return segments


def assistant_prompt(facts: AssistantFacts) -> list[Segment]:
    """For the import assistant: what it may propose, how to work, and everything the app knows
    about the person. The import itself goes in the first message (assistant_context)."""
    profile = facts.profile
    language = _LANGUAGE_NAMES.get(profile.language, "English")
    segments = _filled(_ASSISTANT_RULES, language, facts.ask_below)
    segments += [
        *_line("Name", profile.name),
        *_line("Lives in", profile.city),
        *_line("Cards and banks", profile.banks),
        *_line("About how they spend", profile.about.strip()),
        _p("- Main currency: "),
        _you(profile.main_currency),
        _p("\n\nCategories (id, and the name of the ones they made):\n"),
        *category_segments(facts.categories),
        _p("\n\nTheir payment methods (id: name, kind):\n"),
    ]
    for method in facts.methods:
        segments += [_p(f"- {method.id}: "), _you(method.name), _p(f", {method.kind}\n")]
    if not facts.methods:
        segments.append(_p("- (none yet)\n"))
    segments.append(_p("\nRules they gave:\n"))
    segments += [s for rule in facts.rules for s in (_p("- "), _you(rule), _p("\n"))] or [
        _p("- (none yet)\n")
    ]
    segments.append(_p("\nMerchants they confirmed (descriptor → name (category)):\n"))
    for merchant in facts.known:
        segments += [
            _p("- "),
            _you(f"{merchant.descriptor} → {merchant.name} ({merchant.category})"),
            _p("\n"),
        ]
    if not facts.known:
        segments.append(_p("- (none yet)\n"))
    return segments


@dataclass(frozen=True, slots=True)
class ContextLine:
    # pylint: disable=too-many-instance-attributes
    """One line of the import as the assistant sees it."""

    index: int
    date: str
    descriptor: str
    amount: str
    merchant: str
    category: str
    how: str
    included: bool
    note: str


def assistant_context(card: str, paid_with: str, lines: list[ContextLine]) -> str:
    """The import as it is now: the first message of every assistant request, so the model
    always sees the lines after the changes already applied."""
    rows = "\n".join(
        f"| {line.index} | {line.date} | {line.descriptor} | {line.amount} | {line.merchant} | "
        f"{line.category} | {line.how} | {'yes' if line.included else 'no'} | {line.note} |"
        for line in lines
    )
    return (
        "The import, as it is now.\n"
        f"Card line on the statement: {card or 'not printed'}\n"
        f"What paid, as chosen now: {paid_with or 'nothing yet'}\n\n"
        "| # | Date | Descriptor | Amount | Merchant | Category | How it was found | Included "
        "| Note |\n|---|---|---|---|---|---|---|---|---|\n"
        f"{rows}\n\n"
        "How it was found: memory (they confirmed it), pattern (memory, same descriptor apart "
        "from codes), name (the AI named a merchant they have), ai N% (a new guess), unknown "
        "(nobody knows), edited (they set it), duplicate (already added, can't change)."
    )


FIRST_LOOK = "First look: review this import and propose what's needed."


def assistant_schema() -> dict[str, Any]:
    """The JSON the assistant must answer with. Part of what the model is told, so it lives
    with the prompts."""
    action = {
        "type": "object",
        "properties": {
            "type": {"type": "string", "enum": list(ACTION_TYPES)},
            "rows": {"type": "array", "items": {"type": "integer"}},
            "value": {"type": "string"},
            "detail": {"type": "string"},
            "why": {"type": "string"},
        },
        "required": ["type", "rows", "value", "detail", "why"],
        "additionalProperties": False,
    }
    question = {
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "options": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["text", "options"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "message": {"type": "string"},
            "actions": {"type": "array", "items": action},
            "questions": {"type": "array", "items": question},
        },
        "required": ["message", "actions", "questions"],
        "additionalProperties": False,
    }

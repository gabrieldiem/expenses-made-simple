"""The prompts sent to the AI, built from the person's profile, rules and merchant memory.

Each prompt is a list of segments; a segment marked `personal` came from the person (their
profile, a rule, a merchant they confirmed). The settings page shows the same segments, so what
people see is exactly what the model gets.
"""

from dataclasses import dataclass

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


def reading_prompt(facts: ProfileFacts) -> list[Segment]:
    """For the vision model: copy, don't interpret."""
    others = ", ".join(facts.other_currencies)
    segments = [
        _p(
            "You copy credit card statements and receipts into a table. You do not interpret "
            "them.\n\nReturn only a markdown table with these columns:\n"
            "| Date | Description | Cur | Amount |\n\n"
            "- One row per purchase.\n"
            "- Copy each description exactly as printed, including codes and asterisks.\n"
            "- Copy each amount as printed, with its separators.\n"
            "- Skip payments, interest, taxes, fees, credits and totals.\n"
            "- If a cell can't be read, write ??? in it. Never invent a value.\n\n"
            "About these statements:\n"
        ),
        *_line("Language", facts.statement_language),
        *_line("Issued in", facts.city),
        *_line("Cards", facts.banks),
        _p("- Dates: write them as dd/mm, or dd/mm/yyyy when the year is printed.\n"),
        _p("- Main currency is "),
        _you(facts.main_currency),
        _p(". Some lines may be in "),
        _you(others),
        _p(": put each line's three-letter currency code in Cur."),
    ]
    return segments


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

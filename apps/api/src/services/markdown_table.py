"""Read the markdown table the vision model returns: | Date | Description | Cur | Amount |.

The model copies; this decides. Dates are day/month (with or without a year, as Argentine
statements print them), amounts use either decimal convention, and a cell the model couldn't
read (`???`) drops the row with a reason rather than guessing.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

_CURRENCY_ALIASES = {
    "$": "ARS",
    "ARS": "ARS",
    "PESOS": "ARS",
    "US$": "USD",
    "U$S": "USD",
    "USD": "USD",
    "U$D": "USD",
    "DOLARES": "USD",
    "DÓLARES": "USD",
    "EUR": "EUR",
    "€": "EUR",
    "BRL": "BRL",
    "R$": "BRL",
}
_ISO_DATE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DAY_MONTH = re.compile(r"^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2}|\d{4}))?$")
_UNREADABLE = "???"


@dataclass(frozen=True, slots=True)
class ParsedRow:
    """One purchase read off the statement."""

    line: int
    occurred_on: date
    descriptor: str
    currency: str
    amount_minor: int


@dataclass(frozen=True, slots=True)
class SkippedRow:
    """A table row that didn't become a purchase, and why (`unreadable`, `bad_date`,
    `bad_amount`, `not_a_charge`, `unknown_currency`)."""

    line: int
    text: str
    reason: str


@dataclass(frozen=True, slots=True)
class ParsedTable:
    """Every row, sorted into purchases and skips."""

    rows: tuple[ParsedRow, ...]
    skipped: tuple[SkippedRow, ...]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return all(set(cell) <= set("-: ") and cell for cell in cells)


def parse_amount(text: str) -> int | None:
    """`68.400,00`, `1,234.56`, `42.99`, `1.234` → minor units. None if it isn't a number."""
    cleaned = re.sub(r"[^\d,.\-]", "", text)
    if not cleaned or not re.search(r"\d", cleaned):
        return None
    dot, comma = cleaned.rfind("."), cleaned.rfind(",")
    if dot >= 0 and comma >= 0:
        decimal_mark = "." if dot > comma else ","
    elif comma >= 0:
        decimal_mark = "," if len(cleaned) - comma - 1 in (1, 2) else ""
    elif dot >= 0:
        decimal_mark = "." if len(cleaned) - dot - 1 in (1, 2) else ""
    else:
        decimal_mark = ""
    thousands = {".", ","} - {decimal_mark}
    normalized = "".join(ch for ch in cleaned if ch not in thousands)
    if decimal_mark:
        normalized = normalized.replace(decimal_mark, ".")
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None
    return int((value * 100).to_integral_value())


def parse_day(text: str, today: date) -> date | None:
    """`24/11`, `24/11/26`, `2026-11-24` → a date no later than tomorrow."""
    text = text.strip()
    iso = _ISO_DATE.match(text)
    try:
        if iso:
            return date(int(iso[1]), int(iso[2]), int(iso[3]))
        found = _DAY_MONTH.match(text)
        if not found:
            return None
        day, month, year = int(found[1]), int(found[2]), found[3]
        if year:
            return date(int(year) + (2000 if len(year) == 2 else 0), month, day)
        guess = date(today.year, month, day)
        return guess if guess <= today + timedelta(days=1) else date(today.year - 1, month, day)
    except ValueError:
        return None


def parse_currency(text: str, fallback: str, known: tuple[str, ...]) -> str | None:
    """A currency code from what the model wrote; the main currency when the cell is empty."""
    cleaned = text.strip().upper()
    if not cleaned:
        return fallback
    code = _CURRENCY_ALIASES.get(cleaned, cleaned)
    return code if code in known else None


def _header_index(lines: list[tuple[int, list[str]]]) -> int:
    for index, (_, cells) in enumerate(lines):
        lowered = [c.lower() for c in cells]
        if any("desc" in c for c in lowered) and any(
            "amount" in c or "monto" in c for c in lowered
        ):
            return index
    return -1


def parse_table(
    markdown: str, today: date, main_currency: str, currencies: tuple[str, ...]
) -> ParsedTable:
    """Every purchase in the first table that has Date, Description, Cur and Amount columns."""
    lines = [(n, _cells(raw)) for n, raw in enumerate(markdown.splitlines(), 1) if raw.strip()]
    lines = [(n, cells) for n, cells in lines if len(cells) >= 3 and "|" in markdown]
    header = _header_index(lines)
    body = lines[header + 1 :] if header >= 0 else lines
    rows: list[ParsedRow] = []
    skipped: list[SkippedRow] = []
    for line, cells in body:
        if _is_separator(cells):
            continue
        result = _parse_row(line, cells, today, main_currency, currencies)
        (rows if isinstance(result, ParsedRow) else skipped).append(result)  # type: ignore[arg-type]
    return ParsedTable(tuple(rows), tuple(skipped))


def _parse_row(
    line: int, cells: list[str], today: date, main_currency: str, currencies: tuple[str, ...]
) -> ParsedRow | SkippedRow:
    # pylint: disable=too-many-return-statements
    text = " | ".join(cells)
    if any(_UNREADABLE in cell for cell in cells):
        return SkippedRow(line, text, "unreadable")
    if len(cells) == 3:
        cells = [cells[0], cells[1], "", cells[2]]
    day_text, descriptor, currency_text, amount_text = cells[0], cells[1], cells[2], cells[-1]
    occurred_on = parse_day(day_text, today)
    if occurred_on is None:
        return SkippedRow(line, text, "bad_date")
    amount = parse_amount(amount_text)
    if amount is None:
        return SkippedRow(line, text, "bad_amount")
    if amount <= 0 or not descriptor:
        return SkippedRow(line, text, "not_a_charge")
    currency = parse_currency(currency_text, main_currency, currencies)
    if currency is None:
        return SkippedRow(line, text, "unknown_currency")
    return ParsedRow(line, occurred_on, descriptor.strip()[:160], currency, amount)

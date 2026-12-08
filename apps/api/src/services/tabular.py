"""Rows and columns → purchases. One reader for every shape a statement arrives in: a CSV or
Excel export, JSON records, or the markdown table the reading model writes.

It looks for a header row naming a date, a description and an amount (in Spanish or English),
then reads every row under it. Amounts can sit in one column with a currency column beside it,
or in a pesos column and a dollars column. A Kind column (from the model) says which rows are
purchases; exports where charges are negative are flipped.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Any

from services.cells import parse_amount, parse_currency, parse_day, plain

# pylint: disable=line-too-long
_HEADERS: dict[str, tuple[str, ...]] = {
    "date": ("date", "fecha", "fecha de operacion", "fecha operacion", "fecha de compra", "dia", "transaction date", "posted"),
    "description": ("description", "descripcion", "detalle", "concepto", "comercio", "establecimiento", "merchant", "payee", "details", "movimiento", "referencia"),
    "currency": ("cur", "currency", "moneda", "divisa"),
    "amount": ("amount", "importe", "monto", "total", "valor", "importe en pesos", "monto en pesos", "pesos", "$", "ars"),
    "usd": ("dolares", "usd", "u$s", "us$", "importe en dolares", "monto en dolares", "importe usd"),
    "debit": ("debito", "debe", "cargo", "debit", "withdrawal", "egreso"),
    "credit": ("credito", "haber", "abono", "credit", "deposit", "ingreso"),
    "kind": ("kind", "tipo"),
}  # fmt: skip
# pylint: enable=line-too-long
_PESO_HEADERS = ("pesos", "importe en pesos", "monto en pesos", "$", "ars")
# Kinds the reading model marks. Only these become purchases.
CHARGES = ("purchase", "installment")
_HEADER_SCAN = 15


@dataclass(frozen=True, slots=True)
class ParsedRow:
    """One purchase read off a statement."""

    line: int
    occurred_on: date
    descriptor: str
    currency: str
    amount_minor: int
    # purchase or installment, as the reading model marked it; files read here are purchases.
    kind: str = "purchase"


@dataclass(frozen=True, slots=True)
class SkippedRow:
    """A row that didn't become a purchase, and why: unreadable, bad_date, bad_amount,
    not_a_charge, unknown_currency, or a kind (payment, refund, fee, tax, other)."""

    line: int
    text: str
    reason: str


@dataclass(frozen=True, slots=True)
class ParsedTable:
    """Every row, sorted into purchases and skips. `found` is False when no header was found."""

    rows: tuple[ParsedRow, ...]
    skipped: tuple[SkippedRow, ...]
    found: bool = True


@dataclass(frozen=True, slots=True)
class Context:
    """What a reader needs to know about the person."""

    today: date
    main_currency: str
    currencies: tuple[str, ...]


def _columns(header: list[Any]) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, cell in enumerate(header):
        name = plain(str(cell or ""))
        for role, names in _HEADERS.items():
            if role not in found and name in names:
                found[role] = index
                break
    if "amount" in found and plain(str(header[found["amount"]])) not in _PESO_HEADERS:
        found["amount_any"] = found.pop("amount")
    return found


def _usable(columns: dict[str, int]) -> bool:
    has_amount = any(role in columns for role in ("amount", "amount_any", "usd", "debit"))
    return "date" in columns and "description" in columns and has_amount


def find_header(grid: list[list[Any]]) -> tuple[int, dict[str, int]] | None:
    """The first row (among the first few) that names a date, a description and an amount."""
    for index, row in enumerate(grid[:_HEADER_SCAN]):
        columns = _columns(row)
        if _usable(columns):
            return index, columns
    return None


def _cell(row: list[Any], columns: dict[str, int], role: str) -> Any:
    index = columns.get(role)
    return row[index] if index is not None and index < len(row) else None


def _amounts(
    row: list[Any], columns: dict[str, int], ctx: Context
) -> list[tuple[str | None, int | None]]:
    """(currency, minor) pairs: one per filled amount column. None currency: unknown code."""
    out: list[tuple[str | None, int | None]] = []
    currency_cell = _cell(row, columns, "currency")
    for role, default in (("amount_any", None), ("amount", "ARS"), ("usd", "USD"), ("debit", None)):
        value = _cell(row, columns, role)
        if value is None or str(value).strip() in ("", "-"):
            continue
        if default:
            currency: str | None = default if default in ctx.currencies else None
        else:
            currency = parse_currency(str(currency_cell or ""), ctx.main_currency, ctx.currencies)
        out.append((currency, parse_amount(value)))
    return out


def _row(
    line: int, row: list[Any], columns: dict[str, int], ctx: Context, sign: int
) -> list[ParsedRow | SkippedRow]:
    # pylint: disable=too-many-return-statements
    text = " | ".join(str(c) for c in row if c is not None and str(c).strip())
    if any("???" in str(c) for c in row if c is not None):
        return [SkippedRow(line, text, "unreadable")]
    kind = plain(str(_cell(row, columns, "kind") or "purchase")) or "purchase"
    if kind not in CHARGES:
        return [SkippedRow(line, text, kind)]
    occurred_on = parse_day(_cell(row, columns, "date") or "", ctx.today)
    if occurred_on is None:
        return [SkippedRow(line, text, "bad_date")]
    descriptor = str(_cell(row, columns, "description") or "").strip()
    out: list[ParsedRow | SkippedRow] = []
    for currency, minor in _amounts(row, columns, ctx):
        if minor is None:
            out.append(SkippedRow(line, text, "bad_amount"))
        elif minor * sign <= 0 or not descriptor:
            out.append(SkippedRow(line, text, "not_a_charge"))
        elif currency is None:
            out.append(SkippedRow(line, text, "unknown_currency"))
        else:
            out.append(ParsedRow(line, occurred_on, descriptor[:160], currency, minor * sign, kind))
    return out or [SkippedRow(line, text, "not_a_charge")]


def _sign(body: list[tuple[int, list[Any]]], columns: dict[str, int]) -> int:
    """-1 when most amounts are negative and there's no Kind or Debit column: an account export
    where money out is negative."""
    if "kind" in columns or "debit" in columns:
        return 1
    signs: Counter[bool] = Counter()
    for _, row in body:
        for role in ("amount_any", "amount", "usd"):
            minor = parse_amount(_cell(row, columns, role) or "")
            if minor:
                signs[minor > 0] += 1
    return -1 if signs[False] > signs[True] else 1


def read_grid(grid: list[list[Any]], ctx: Context) -> ParsedTable:
    """Every purchase under the first usable header row."""
    header = find_header(grid)
    if header is None:
        return ParsedTable((), (), found=False)
    start, columns = header
    body = [
        (n, row)
        for n, row in enumerate(grid[start + 1 :], start + 2)
        if any(str(c or "").strip() for c in row)
    ]
    sign = _sign(body, columns)
    results = [item for line, row in body for item in _row(line, row, columns, ctx, sign)]
    return ParsedTable(
        rows=tuple(r for r in results if isinstance(r, ParsedRow)),
        skipped=tuple(r for r in results if isinstance(r, SkippedRow)),
    )


def records_to_grid(records: list[dict[str, Any]]) -> list[list[Any]]:
    """JSON objects → a header row of their keys and one row per object."""
    keys: list[str] = []
    for record in records:
        keys += [k for k in record if k not in keys]
    return [keys] + [[record.get(k) for k in keys] for record in records]

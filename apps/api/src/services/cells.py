"""Single values from statements: amounts, dates and currencies, in whichever convention the
bank printed them. Argentine banks write 1.234,56 and 05-Dic-25; exports often write 1234.56."""

import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

_CURRENCY_ALIASES = {
    "$": "ARS",
    "ARS": "ARS",
    "AR$": "ARS",
    "PESOS": "ARS",
    "PESO": "ARS",
    "US$": "USD",
    "U$S": "USD",
    "USD": "USD",
    "U$D": "USD",
    "DOLARES": "USD",
    "DOLAR": "USD",
    "EUR": "EUR",
    "€": "EUR",
    "EUROS": "EUR",
    "BRL": "BRL",
    "R$": "BRL",
    "REALES": "BRL",
}
_MONTHS = {
    "ene": 1, "jan": 1, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "aug": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12, "dec": 12,
}  # fmt: skip
_ISO_DATE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ].*)?$")
_DAY_MONTH = re.compile(r"^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2}|\d{4}))?$")
_DAY_NAME = re.compile(r"^(\d{1,2})[\s/.-]+([a-z]{3})[a-z]*\.?(?:[\s/.-]+(\d{2}|\d{4}))?$")


def plain(text: str) -> str:
    """Lower-case, accents removed, spaces collapsed: for comparing words."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", folded.strip().lower())


def parse_amount(text: str | int | float | Decimal) -> int | None:
    """`68.400,00`, `1,234.56`, `42.99`, `1.234`, `-1.500`, or a number → minor units."""
    if isinstance(text, (int, float, Decimal)) and not isinstance(text, bool):
        return int((Decimal(str(text)) * 100).to_integral_value())
    raw = str(text).strip()
    negative = (
        raw.startswith("-") or raw.endswith("-") or (raw.startswith("(") and raw.endswith(")"))
    )
    cleaned = re.sub(r"[^\d,.]", "", raw)
    if not re.search(r"\d", cleaned):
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
    minor = int((value * 100).to_integral_value())
    return -minor if negative else minor


def _with_year(day: int, month: int, year: str | None, today: date) -> date:
    if year:
        return date(int(year) + (2000 if len(year) == 2 else 0), month, day)
    guess = date(today.year, month, day)
    return guess if guess <= today + timedelta(days=1) else date(today.year - 1, month, day)


def parse_day(value: str | date | datetime, today: date) -> date | None:
    """`24/11`, `24/11/26`, `2026-11-24`, `05-Dic-25`, `5 dic`, or a date → a date. Without a
    year, the latest year that isn't after tomorrow."""
    # pylint: disable=too-many-return-statements
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = plain(str(value))
    try:
        iso = _ISO_DATE.match(text)
        if iso:
            return date(int(iso[1]), int(iso[2]), int(iso[3]))
        numeric = _DAY_MONTH.match(text)
        if numeric:
            return _with_year(int(numeric[1]), int(numeric[2]), numeric[3], today)
        named = _DAY_NAME.match(text)
        if named and named[2] in _MONTHS:
            return _with_year(int(named[1]), _MONTHS[named[2]], named[3], today)
    except ValueError:
        return None
    return None


def parse_currency(text: str, fallback: str, known: tuple[str, ...]) -> str | None:
    """A currency code from a code or symbol; `fallback` when the cell is empty."""
    cleaned = plain(str(text)).upper()
    if not cleaned:
        return fallback
    code = _CURRENCY_ALIASES.get(cleaned, cleaned)
    return code if code in known else None

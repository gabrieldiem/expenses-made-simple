"""What the vision model writes → purchases: dates, amounts, currencies, unreadable cells."""

from datetime import date

import pytest

from services.markdown_table import parse_amount, parse_day, parse_table

TODAY = date(2026, 12, 8)
CURRENCIES = ("ARS", "USD", "EUR", "BRL")


@pytest.mark.parametrize(
    ("text", "minor"),
    [
        ("68.400,00", 6_840_000),
        ("1,234.56", 123_456),
        ("42.99", 4_299),
        ("42,99", 4_299),
        ("1.234", 123_400),
        ("1,234", 123_400),
        ("$ 249.990,00", 24_999_000),
        ("US$ 20", 2_000),
        ("-1.500,00", -150_000),
    ],
)
def test_amounts_in_either_decimal_convention(text, minor):
    assert parse_amount(text) == minor


def test_an_amount_without_digits_is_not_a_number():
    assert parse_amount("—") is None


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("24/11", date(2026, 11, 24)),
        ("06/12", date(2026, 12, 6)),
        ("09/12", date(2026, 12, 9)),  # tomorrow still counts as this year (time zones)
        ("20/12", date(2025, 12, 20)),  # later than tomorrow: last year's statement
        ("24/11/25", date(2025, 11, 24)),
        ("2026-11-24", date(2026, 11, 24)),
    ],
)
def test_day_month_dates_get_the_latest_year_that_isnt_in_the_future(text, day):
    assert parse_day(text, TODAY) == day


def test_impossible_dates_are_rejected():
    assert parse_day("31/02", TODAY) is None
    assert parse_day("yesterday", TODAY) is None


def test_a_table_becomes_purchases_and_reasons_for_the_rest():
    markdown = """Here is the table:

| Date  | Description            | Cur | Amount     |
|-------|------------------------|-----|------------|
| 24/11 | MERPAGO*NOLAGASTROPUB  | ARS |  68.400,00 |
| 28/11 | AMZN Mktp US*7H22K91PL | USD |      42.99 |
| 29/11 | SU PAGO EN PESOS       | ARS | -150.000,00 |
| ???   | CAFE MARTINEZ SUC 48   | ARS |   6.500,00 |
| 30/11 | DIDI *VIAJE            |     |   8.200,00 |
| 01/12 | SOMETHING              | JPY |   1.000    |
"""
    table = parse_table(markdown, TODAY, "ARS", CURRENCIES)
    assert [(r.descriptor, r.currency, r.amount_minor) for r in table.rows] == [
        ("MERPAGO*NOLAGASTROPUB", "ARS", 6_840_000),
        ("AMZN Mktp US*7H22K91PL", "USD", 4_299),
        ("DIDI *VIAJE", "ARS", 820_000),
    ]
    assert [s.reason for s in table.skipped] == ["not_a_charge", "unreadable", "unknown_currency"]


def test_prose_without_a_table_reads_as_nothing():
    table = parse_table("I can't read this image.", TODAY, "ARS", CURRENCIES)
    assert table.rows == () and table.skipped == ()

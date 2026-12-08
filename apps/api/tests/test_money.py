"""Conversion: each purchase at its own month's rate, the nearest month standing in."""

from datetime import date
from decimal import Decimal

from services.money import RateTable, shift_month


def _table() -> RateTable:
    table = RateTable()
    table.put("ARS", date(2026, 7, 1), Decimal(1300))
    table.put("ARS", date(2026, 11, 1), Decimal(1400))
    table.put("EUR", date(2026, 11, 1), Decimal("0.9"))
    return table


def test_a_month_without_a_rate_uses_the_closest_earlier_one_then_later():
    table = _table()
    assert table.rate("ARS", date(2026, 9, 1)) == 1300
    assert table.rate("ARS", date(2026, 12, 1)) == 1400
    assert table.rate("ARS", date(2026, 1, 1)) == 1300
    assert table.rate("USD", date(2000, 1, 1)) == 1


def test_converting_between_two_non_dollar_currencies_goes_through_the_dollar():
    table = _table()
    assert table.convert(140_000, "ARS", "USD", date(2026, 11, 1)) == 100
    assert table.convert(100, "USD", "ARS", date(2026, 7, 1)) == 130_000
    assert table.convert(140_000, "ARS", "EUR", date(2026, 11, 1)) == 90


def test_a_currency_without_any_rate_cant_be_converted_and_is_reported():
    table = _table()
    assert table.convert(1000, "BRL", "ARS", date(2026, 11, 1)) is None
    assert table.missing({"ARS", "USD", "BRL"}) == ["BRL"]


def test_months_shift_across_years():
    assert shift_month(date(2026, 1, 1), -1) == date(2025, 12, 1)
    assert shift_month(date(2026, 12, 1), 1) == date(2027, 1, 1)

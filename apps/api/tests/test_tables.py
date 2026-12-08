"""Statement tables → purchases: values in either convention, any header shape, and the reading
model's Kind column deciding what counts."""

from datetime import date

import pytest

from services.cells import parse_amount, parse_day
from services.markdown_table import parse_table
from services.tabular import Context, read_grid

TODAY = date(2026, 12, 8)
CTX = Context(TODAY, "ARS", ("ARS", "USD", "EUR", "BRL"))


@pytest.mark.parametrize(
    ("text", "minor"),
    [
        ("68.400,00", 6_840_000),
        ("1,234.56", 123_456),
        ("42.99", 4_299),
        ("42,99", 4_299),
        ("1.234", 123_400),
        ("$ 249.990,00", 24_999_000),
        ("US$ 20", 2_000),
        ("-1.500,00", -150_000),
        ("1.500,00-", -150_000),
        ("(250,00)", -25_000),
        (1234.5, 123_450),
    ],
)
def test_amounts_in_either_decimal_convention(text, minor):
    assert parse_amount(text) == minor


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("24/11", date(2026, 11, 24)),
        ("09/12", date(2026, 12, 9)),  # tomorrow still counts as this year (time zones)
        ("20/12", date(2025, 12, 20)),  # later than tomorrow: last year's statement
        ("24/11/25", date(2025, 11, 24)),
        ("2026-11-24", date(2026, 11, 24)),
        ("05-Dic-25", date(2025, 12, 5)),
        ("5 ago", date(2026, 8, 5)),
        ("17-Sept-26", date(2026, 9, 17)),
    ],
)
def test_dates_as_argentine_statements_print_them(text, day):
    assert parse_day(text, TODAY) == day


def test_the_models_table_keeps_purchases_and_installments_and_says_why_it_left_the_rest():
    markdown = """Here is the table:

| Date | Description | Cur | Amount | Kind |
|---|---|---|---|---|
| 24/11/2026 | MERPAGO*NOLAGASTROPUB | ARS | 68.400,00 | purchase |
| 25/11/2026 | ZARA ALTO PALERMO C.02/06 | ARS | 31.666,67 | installment |
| 28/11/2026 | AMZN Mktp US*7H22K91PL | USD | 42,99 | purchase |
| 29/11/2026 | SU PAGO EN PESOS | ARS | -350.000,00 | payment |
| 30/11/2026 | IMPUESTO DE SELLOS | ARS | 1.234,50 | tax |
| ??? | CAFE MARTINEZ SUC 48 | ARS | 6.500,00 | purchase |
| 01/12/2026 | SOMETHING | JPY | 1.000 | purchase |
"""
    table = parse_table(markdown, CTX)
    assert [(r.descriptor, r.currency, r.amount_minor) for r in table.rows] == [
        ("MERPAGO*NOLAGASTROPUB", "ARS", 6_840_000),
        ("ZARA ALTO PALERMO C.02/06", "ARS", 3_166_667),
        ("AMZN Mktp US*7H22K91PL", "USD", 4_299),
    ]
    assert [s.reason for s in table.skipped] == ["payment", "tax", "unreadable", "unknown_currency"]


def test_a_pesos_column_and_a_dollars_column_each_make_their_own_purchase():
    grid = [
        ["Resumen Visa Galicia"],
        ["Fecha", "Comprobante", "Detalle", "Pesos", "Dólares"],
        ["05-Dic-25", "000123", "FARMACITY 215", "12.400,00", ""],
        ["06-Dic-25", "000124", "OPENAI *CHATGPT SUBSCR", "", "20,00"],
    ]
    rows = read_grid(grid, CTX).rows
    assert [(r.descriptor, r.currency, r.amount_minor) for r in rows] == [
        ("FARMACITY 215", "ARS", 1_240_000),
        ("OPENAI *CHATGPT SUBSCR", "USD", 2_000),
    ]


def test_an_account_export_where_money_out_is_negative_is_flipped_and_deposits_left_out():
    grid = [
        ["Fecha", "Descripción", "Monto", "Moneda"],
        ["2026-12-01", "Pago con QR KIOSCO", "-3.500,00", "ARS"],
        ["2026-12-02", "Transferencia recibida", "150.000,00", "ARS"],
        ["2026-12-03", "Compra Mercado Libre", "-45.990,00", "ARS"],
    ]
    table = read_grid(grid, CTX)
    assert [(r.descriptor, r.amount_minor) for r in table.rows] == [
        ("Pago con QR KIOSCO", 350_000),
        ("Compra Mercado Libre", 4_599_000),
    ]
    assert [s.reason for s in table.skipped] == ["not_a_charge"]


def test_debit_and_credit_columns():
    grid = [
        ["Date", "Description", "Debit", "Credit"],
        ["01/12/2026", "COTO", "10.000,00", ""],
        ["02/12/2026", "SUELDO", "", "900.000,00"],
    ]
    table = read_grid(grid, CTX)
    assert [(r.descriptor, r.amount_minor) for r in table.rows] == [("COTO", 1_000_000)]


def test_without_a_recognizable_header_nothing_is_guessed():
    assert read_grid([["a", "b"], ["1", "2"]], CTX).found is False


def test_a_perfect_reading_of_every_eval_case_scores_full_marks():
    """The eval's expected purchases, written back as the model should, parse to themselves:
    the scoring and the parser agree on what a right answer is."""
    from services.reading_eval import load_cases, score  # pylint: disable=import-outside-toplevel

    for case in load_cases():
        lines = ["| Date | Description | Cur | Amount | Kind |", "|---|---|---|---|---|"]
        for day, descriptor, currency, minor in case.expected:
            d = date.fromisoformat(day)
            amount = f"{minor // 100:,}".replace(",", ".") + f",{minor % 100:02d}"
            lines.append(f"| {d:%d/%m/%Y} | {descriptor} | {currency} | {amount} | purchase |")
        result = score(
            case, parse_table("\n".join(lines), Context(case.today, "ARS", CTX.currencies)).rows
        )
        assert (result.recall, result.precision, result.exact_descriptors) == (
            1.0,
            1.0,
            len(case.expected),
        ), case.name


@pytest.mark.parametrize(
    ("descriptor", "expected"),
    [
        ("ZARA ALTO PALERMO C.02/06", (2, 6)),
        ("FRAVEGA CUOTA 3/12", (3, 12)),
        ("MUEBLES CUOTA 03 DE 06", (3, 6)),
        ("MERPAGO*MERCADOLIBRE 02/06", (2, 6)),
        ("STEAMGAMES.COM 4259522", None),
        ("SOMETHING 7/3", None),
    ],
)
def test_installment_marks(descriptor, expected):
    from services.installments import installment_of  # pylint: disable=import-outside-toplevel

    found = installment_of(descriptor)
    assert ((found.number, found.count) if found else None) == expected

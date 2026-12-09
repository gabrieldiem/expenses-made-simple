"""Duplicate lines (PRODUCT.md → Statement imports → Duplicates): the same purchase read twice,
from the same file or from a picture of it, is added once."""

import uuid
from datetime import date

import pytest

from services.duplicates import Line, Recorded, alike, looks_imported, repeated

DAY = date(2026, 12, 2)
COTO = "m-coto"


def _recorded(descriptor: str | None = "COTO CICSA SUC 112", **changes) -> Recorded:
    fields = {
        "id": uuid.uuid4(),
        "occurred_on": DAY,
        "amount_minor": 1_250_000,
        "currency": "ARS",
        "merchant_id": COTO,
        "merchant_name": "Coto",
        "descriptor": descriptor,
    }
    return Recorded(**(fields | changes))


def _line(descriptor: str = "COTO CICSA SUC 112", **changes) -> Line:
    fields = {
        "occurred_on": DAY,
        "amount_minor": 1_250_000,
        "currency": "ARS",
        "descriptor": descriptor,
        "merchant_id": None,
        "name": descriptor,
    }
    return Line(**(fields | changes))


@pytest.mark.parametrize(
    ("first", "second", "same"),
    [
        ("COTO CICSA SUC 112", "COTO CICSA SUC 98", True),  # another branch's reference
        ("MERPAGO*LAFAROLADEPAL", "MERPAGO*LAFAROLADEPAI", True),  # a screenshot misread
        ("DLO*RAPPI", "DLO*RAPPI ARGENTINA", True),  # cut short on one print
        ("MERPAGO*LAFAROLA", "MERPAGO*KDSGN", False),  # two sellers on one platform
        ("YPF", "SHELL", False),
    ],
)
def test_descriptors_alike_when_one_print_explains_the_other(first, second, same):
    assert alike(first, second) is same


def test_a_line_read_differently_from_a_screenshot_is_the_purchase_on_record():
    assert repeated([_line("COTO CICSA SUC 1l2")], [_recorded()]) == {0}


def test_a_known_merchant_repeats_whatever_its_descriptor_says():
    line = _line("SUPERMERCADO", merchant_id=COTO)
    assert repeated([line], [_recorded()]) == {0}


def test_a_different_day_amount_or_currency_is_another_purchase():
    on_record = [_recorded()]
    assert repeated([_line(occurred_on=date(2026, 12, 3))], on_record) == set()
    assert repeated([_line(amount_minor=1_250_001)], on_record) == set()
    assert repeated([_line(currency="USD")], on_record) == set()


def test_another_seller_with_the_same_charge_is_another_purchase():
    assert repeated([_line("FARMACITY 215")], [_recorded()]) == set()


def test_a_purchase_typed_by_hand_is_matched_by_its_merchant_name():
    on_record = [_recorded(descriptor=None, merchant_name="Farmacity", merchant_id="m-f")]
    assert repeated([_line("FARMACITY SUC 215")], on_record) == {0}


def test_the_next_installment_keeps_the_date_and_amount_but_is_a_new_charge():
    on_record = [_recorded("ZARA ALTO PALERMO C.02/06")]
    assert repeated([_line("ZARA ALTO PALERMO C.03/06")], on_record) == set()
    assert repeated([_line("ZARA ALTO PALERMO C.02/06")], on_record) == {0}


def test_each_purchase_on_record_accounts_for_one_line_only():
    lines = [_line(), _line()]  # two identical charges on one statement
    assert repeated(lines, [_recorded()]) == {0}
    assert repeated(lines, [_recorded(), _recorded()]) == {0, 1}


@pytest.mark.parametrize(
    ("lines", "repeats", "looks"), [(10, 5, True), (10, 4, False), (1, 1, False), (2, 1, True)]
)
def test_a_statement_looks_imported_when_half_its_lines_are_on_record(lines, repeats, looks):
    assert looks_imported(lines, repeats) is looks

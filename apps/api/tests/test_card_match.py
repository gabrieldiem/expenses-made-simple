"""Which card a statement is for: the model copies a card line, the code picks the card."""

from services.card_match import method_for_card
from services.markdown_table import card_line


def test_the_card_line_is_read_and_unknown_means_nothing():
    assert card_line("Card: Visa Galicia ending 4821\n\n| Date |") == "Visa Galicia ending 4821"
    assert card_line("card: `Amex Gold 1004`") == "Amex Gold 1004"
    assert card_line("Card: unknown\n| a | b | c |") == ""
    assert card_line("Card: Visa Banco Santander ending unknown") == "Visa Banco Santander"
    assert card_line("| Card: 1 | b | c |") == ""
    assert card_line("| Date | Description |") == ""


def test_only_one_card_with_the_same_last_four_digits_is_picked():
    methods = [("a", "Visa Galicia 4821"), ("b", "Amex 1004"), ("c", "Cash")]
    assert method_for_card("Visa Banco Galicia ending 4821", methods) == "a"
    assert method_for_card("Mastercard 5555", methods) is None
    assert method_for_card("Visa Galicia", methods) is None
    twice = methods + [("d", "Visa Galicia old 4821")]
    assert method_for_card("Visa 4821", twice) is None
    # Part of a longer number isn't the last four digits.
    assert method_for_card("Account 48215", methods) is None

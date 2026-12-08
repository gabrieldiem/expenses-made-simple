"""The prompts carry what the person told the app, and mark it as theirs."""

from services.prompts import KnownMerchant, ProfileFacts, merchant_prompt, reading_prompt, render

FACTS = ProfileFacts(
    name="Gabi",
    city="Buenos Aires",
    statement_language="Spanish",
    banks="Visa Galicia",
    about="I pay most things with Mercado Pago.",
    language="es",
    main_currency="ARS",
    other_currencies=("USD",),
)


def test_the_reading_prompt_asks_for_the_four_columns_and_the_persons_details():
    text = render(reading_prompt(FACTS))
    assert "| Date | Description | Cur | Amount |" in text
    assert "Visa Galicia" in text and "Main currency is ARS" in text


def test_the_merchant_prompt_carries_rules_memory_threshold_and_language_as_personal():
    segments = merchant_prompt(
        FACTS, ["YPF is Transport"], [KnownMerchant("COTO CICSA SUC 112", "Coto", "groceries")], 85
    )
    personal = {s.text for s in segments if s.personal}
    assert {
        "YPF is Transport",
        "COTO CICSA SUC 112 → Coto (groceries)",
        "85%",
        "Spanish",
    } <= personal
    assert "groceries, dining" in render(segments)


def test_empty_profile_fields_are_left_out_rather_than_blank():
    facts = ProfileFacts("Gabi", "", "", "", "", "en", "ARS", ("USD",))
    text = render(reading_prompt(facts))
    assert "Issued in" not in text and "Cards" not in text
    assert "(none yet)" in render(merchant_prompt(facts, [], [], 90))

# Money, currencies and exchange rates

The product rules are in [PRODUCT.md](../PRODUCT.md#money). This page is about why they're built this way.

## Integers with a currency, never converted at rest

Every amount is an integer in minor units with its currency code beside it: in the database (`BIGINT` + `CHAR(3)`), in the API (`amount_minor`, `value`) and in the web until `formatMoney` prints it. No floats anywhere money is added up.

A purchase is stored in the currency it was charged in and never converted when written. In Argentina the peso moves every month; storing a converted amount would freeze a rate that the person may later correct, and would make "show me this in dollars" lossy. Conversion happens at read time (`services/conversion.py`), with the rate of the purchase's own month.

## Rates per dollar, per person, per month

A rate is "units of this currency per US dollar" for one month (`exchange_rates`, primary key person + month + currency). Quoting everything against the dollar lets any pair convert through it (pesos to euros is `amount × EUR/USD ÷ ARS/USD`) with one number per currency per month. USD is always 1, which is why `money.currencies` must include it.

Rates are per person because which rate matters is personal in Argentina (official, MEP, card with taxes), and a person may want their own numbers. The `rate_kind` on the profile records which one they follow; fetching rates automatically is in the backlog.

A month without a rate uses the closest month that has one, earlier first, then later (`RateTable.rate`). A currency with no rate at all can't be converted: those purchases are left out of converted totals and the overview lists the currency in `missing_rates`, so the gap is visible rather than silently zero.

## Rounding

Conversion rounds half to even to a whole minor unit, per purchase, before summing. Totals of converted values can differ by a few cents from converting a total; that's the right trade, because each purchase's own value is what lists and tooltips show.

## Where the time zone matters

"Today" (the current month, how many days have happened, which months are in the future) is the date in `calendar.time_zone` (Buenos Aires by default), not UTC: in the evening in Argentina, UTC is already tomorrow. Statement dates have no time and are stored as dates.

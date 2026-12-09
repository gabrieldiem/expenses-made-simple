# Glossary

Use these names in code (tables, classes, endpoints), API fields and UI copy. Add a term here before using a new one.

| Term | Meaning | Code name |
|---|---|---|
| Purchase | One expense, in the currency it was charged in. "Transactions" in the UI's page title | `transaction` |
| Minor units | An amount in cents of its currency, always an integer | `amount_minor` |
| Main currency | The currency a person's totals open in | `main_currency` |
| Exchange rate | Units of a currency per US dollar, for one month | `exchange_rate.per_usd` |
| Value | A purchase's amount converted to the currency being viewed | `value` |
| Statement | A card statement or receipt, as a PDF or picture | — |
| Import | One uploaded statement on its way to becoming purchases | `statement_import` |
| Descriptor | The text a bank prints for a purchase, like `COTO CICSA SUC 112` | `descriptor` |
| Descriptor key | The descriptor upper-cased with spaces collapsed; what memory matches | `descriptor_key` |
| Stem | The key without trailing reference codes and installment marks | `descriptor_stem()` |
| Merchant | Where money went; one per descriptor, or one per name when added by hand | `merchant` |
| Merchant memory | Everything a person's merchants say about descriptors | `merchants` |
| Confirmed / guessed / unknown | Who identified a merchant: the person, the AI, nobody yet | `merchant.status` |
| Confidence | How sure the AI was, 0–100; 100 once confirmed | `confidence` |
| Needs your eye | A guess below the person's threshold, waiting in the review queue | `needs_review` |
| Threshold | The confidence under which guesses wait for the person | `ask_below` |
| Trust | you, ai or review: how much a purchase's filing can be trusted | `trust` |
| Rule | A sentence the person teaches the merchant model | `merchant_rule` |
| Reading model / merchant model | The model that copies statements / the one that identifies merchants | `reading_model`, `merchant_model` |
| Gateway | One AI provider behind the app's interface | `AiGateway` |
| Category | Where a purchase is filed (Groceries … Travel); Unsorted when nobody knows | `category` |
| Own category | One a person made, like Cloud; its id is `c-` and eight hex digits | `OwnCategory`, `own` |
| Card line | The statement's own words for which card it's for, copied by the reading model | `card` |
| Assistant | The AI on the review screen that proposes changes and asks; it never changes anything itself | `ImportAssistant` |
| Proposal / action | What one assistant answer proposes / one change in it, applied only when the person keeps it | `Proposal`, `ProposedAction` |
| Payment method | A card, account or cash | `payment_method` |
| Nerd view | Every AI call of a pending import, word for word, on its review screen | `Inference`, `Trace` |
| Backoffice | What the AI cost the whole server, for the emails in `ADMIN_EMAILS` | `admin` |
| Recurring charge | A merchant that charges every month on about the same day | `recurring` |
| Fixed / everyday | Purchases from recurring merchants / all the others | `fixed` |
| Insight | A sentence on the overview, as an i18n key with variables | `insight` |

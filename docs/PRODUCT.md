# Expenses made simple: product spec

The source of truth for product rules. The prototype (`docs/prototype/index.html`) shows how it should feel; where the two disagree, this file wins.

## Who and why

One person (or a household, each with their own account) living in Argentina wants to see where their money goes. Most spending is in pesos, some in dollars (subscriptions, online shopping, travel). Card statements are hard to read: descriptors like `MERPAGO*LAFAROLADEPAL` or `DLO*RAPPI` don't say what was bought. The app turns statements into purchases with as little typing as possible and shows the month from every angle.

## Pages

| Page | EN / ES | Purpose |
|---|---|---|
| Overview | Overview / Resumen | The month's total against last month, stat tiles, insights, and every chart |
| Transactions | Transactions / Movimientos | One month's purchases, or all of them: search, filter by category and card, edit one, change or delete many at once |
| Import | Import / Importar | Drop a statement, watch it read and matched, add it or discard it |
| Merchant memory | Merchant memory / Memoria de comercios | Guesses waiting for the person, and everything memory knows |
| You & settings | You & settings / Vos y ajustes | Profile, currencies and rates, AI model and key, rules, cards, your data, and the exact prompts |
| Backoffice | Backoffice / Backoffice | Admins only: what the AI cost the whole server (see Accounts) |

Desktop (≥960 px) shows a side rail; phones show a dock at the bottom. The top bar has the month and currency pickers (Overview and Transactions), Add expense and Import statement. **N** opens Add expense from anywhere; a file dropped anywhere starts an import.

## Money

- Every purchase keeps the **currency it was charged in** and its amount in minor units (cents). Supported currencies are configured (`money.currencies`, ARS, USD, EUR and BRL by default); USD must be one of them.
- Each person has a **main currency** (ARS for new accounts). Totals and charts open in it; the top bar switches to any other.
- **Exchange rates** are per person and per month, as units of a currency per US dollar. A purchase converts with the rate of its own month. A month without a rate uses the closest month that has one, earlier first. A currency with no rate at all is left out of converted totals, and the overview says so.
- Which rate a person follows (official, MEP, card, their own numbers) is a profile setting; for now the numbers are typed in Settings.

## Purchases

- **Added by hand:** amount, currency, where (a merchant name), category, date (today or earlier, at most ten years back), what paid for it, a note. A new name becomes a confirmed merchant; a known name reuses it and suggests its category.
- **Imported** from a statement (below), or **demo** (the seed).
- A purchase's category is its own if set, else its merchant's. A merchant nobody could identify files its purchases as **Unsorted**.
- **Categories** are the eight built-in ones plus any the person makes (Cloud, Kids), in Settings or through the assistant. Their own categories are usable everywhere a built-in one is and take one of the eight chart colors (the least used, unless they pick). Deleting one moves its merchants to Unsorted; purchases filed under it follow their merchant again.
- Changing a purchase's category changes that purchase only. Confirming a merchant changes all of them.
- **Editing** a purchase changes its amount, currency, date, category, what paid and note. Who it was belongs to merchant memory: renaming or merging a merchant there moves every purchase from it.
- **Many at once:** chosen purchases (any filter, in one month or all of them) can get a card, no card or a category in one step, or be deleted. If any of them isn't the person's, nothing changes.

## Statement imports

1. **Upload** a PDF, JPEG, PNG, WebP or GIF, up to `ai.max_file_mb` (20 MB). The upload answers at once; reading happens in the background and the page follows it.
2. **Read:** the reading model copies every purchase into a markdown table `| Date | Description | Cur | Amount |`, exactly as printed. It doesn't interpret. Payments, interest, taxes, fees, credits and totals are left out. A cell it can't read is `???`.
3. **Parse** (the api, not the model): dates as day/month with the latest year that isn't in the future, amounts in either decimal convention, currencies from codes or symbols (`$` is pesos, `US$`/`U$S` dollars). Rows with `???`, negative amounts or unknown currencies are skipped.
4. **Match** each descriptor against merchant memory: the exact descriptor first, then its **stem** (without trailing reference codes like `#10234`, `SUC 112`, `*2K4L87QZ1` or installment marks like `C.03/06`). A tail without digits is a name, so `MERPAGO*X` and `MERPAGO*Y` stay different sellers.
5. **Guess** the rest: the merchant model gets every unknown descriptor at once and returns a merchant name, a category, a confidence (0–100) and a one-sentence reason in the person's language. A guess under 40, or with a category outside the catalog, is **unknown** and files as Unsorted.
6. **Duplicates:** a line is already added when a recorded purchase has its day, amount and currency and the same seller: the same merchant, a descriptor that reads the same or nearly (same stem, one inside the other, or a misreading away, as from a screenshot of the same statement), or its name. Each recorded purchase accounts for one line, so two identical charges on one statement stay two; another installment of the same purchase (3 of 6 after 2 of 6) is a new charge. Lines are checked when read and again when added, so two imports of one statement waiting at the same time add it once. When half the lines or more are already added, the review says the statement looks already imported; when the same file waits in another import, it says that too.
7. **What paid:** the reading model also copies the statement's card line (network, bank, last four digits). When exactly one of the person's payment methods has those four digits in its name, it's chosen; otherwise the assistant proposes one, or a new one named after the card.
8. **Review:** each line's category and merchant can be changed on the spot, and lines can be left out. Naming a line's merchant teaches merchant memory at once: that descriptor names the merchant from then on, and past purchases read from it follow.
9. **The assistant** takes a first look as soon as the lines are matched, and answers whatever the person writes. It sees every line and what the app knows about them (categories, cards, rules, confirmed merchants), and **proposes** changes (a line's category or merchant, leaving lines out, notes, the card, a new card or category, a rule) and **asks** what it can't work out, with options to click. Nothing changes until the person applies; what they apply is stored right away. When they state a general preference, it proposes the rule itself, so nothing has to be said twice. It never proposes the same change twice.
10. The person **adds** the lines left in, or **discards** the import. An import never added or discarded is forgotten after `imports.keep_minutes`.
11. **Nerd view:** the review screen can show every AI call made for the import, word for word: the system prompt, the messages and parameters as sent (the file itself left out), the raw answer, and the model, effort, key, stop reason, request id, tokens, time and cost. It's only there because only a pending import keeps them; it goes when the import is added or discarded.
12. A failure (no key, key refused, provider busy or down, model refused, no table in the answer) ends the import with a reason and a way to fix it. When the assistant can't answer, the lines stay as they are and it says why.

## Merchant memory

- A merchant is **confirmed** (by the person, or added by hand), **guessed** (by the AI) or **unknown**.
- A guess **needs your eye** when it isn't confirmed and its confidence is below the person's threshold (`ai.ask_below`, 90 by default, adjustable 50–99 in Settings). Merchant memory lists them, least sure first.
- Confirming sets a name and category; every past and future purchase from that merchant follows, and the merchant joins the prompt as a known example.
- **Rules** are plain sentences ("anything from YPF is Transport"), written in Settings or proposed by the assistant, up to 50, added to the merchant prompt word for word. The same rule is never stored twice.
- **Trust** of a purchase: *you* (confirmed or added by hand), *AI* (a confident guess), *review* (needs your eye).

## The overview

For one month in one currency. Every number comes from the api.

- **Total** for the month. In the current month, compared with the **same days** of last month; otherwise with the whole of last month.
- **Charged in:** how much was charged in each currency, in that currency, plus the dollar rate used.
- **Running total** day by day, this month against last.
- **Stat tiles** with a six-month sparkline: daily average (over the days that have happened), purchases, largest purchase, recurring charges so far.
- **Insights** (three):
  - the category that moved most against the same point of last month (or "first month on record");
  - how much is still unsorted, with a link to Merchant memory (or "everything is sorted");
  - in the current month, the **pace**: spending so far, plus the everyday daily pace for the days left, plus recurring charges still due this month; in a past month, the busiest day.
- **Donuts:** by currency, by card (payment method), fixed vs everyday, who identified it; by category (linked to a ranked list; a slice or row opens its purchases); top five merchants against everyone else.
- **Month by month:** the last six months stacked by category; picking one focuses the page on it.
- **Every day:** a calendar heatmap since the first month, six steps of one blue.
- **Weekly rhythm:** average spent per occurrence of each weekday in the month.
- **Recurring charges:** a merchant is recurring when, within the last three months, it charged in at least two of them, never twice in one month, on days of the month within 3 of each other and amounts within 25% of their median (`recurring.*`). Each shows its day, last amount, the next date and how far away it is. Purchases from recurring merchants are "fixed"; the rest are "everyday".

## AI settings

- **Provider** (Anthropic for now) and a **model per job**: reading statements and understanding merchants. Haiku 5.5 is the default for both; Sonnet 5.5 and Opus 5.5 are offered for harder statements.
- **API key:** the person's own, encrypted at rest, never shown again (only its last four characters). Without one, the server's key (`ANTHROPIC_API_KEY`) is used if the operator set it. **Test** checks the key against both models without spending tokens.
- **The exact prompts** are shown in Settings, with the parts that came from the person highlighted.

## Accounts

- Sign in with Google. `ALLOWED_EMAILS` limits who can create an account. In development, sign-in by email alone (`DEV_LOGIN_ENABLED`), refused in production.
- **Download my data:** everything as JSON (`format`, `version`), or purchases as CSV.
- **Delete my account:** type your email; everything goes.
- **Backoffice** (`/admin`): for the emails in `ADMIN_EMAILS` only; anyone else gets a 404. It shows what the AI cost the whole server, this month and all time, month by month by job, by key (the server's or each person's own, told apart by a fingerprint and the last four characters), by model and by person, and the latest calls: costs, tokens and emails, never what was sent. A deleted account takes its usage with it. Each person still sees their own usage in Settings.

## i18n

- English and Spanish (Argentina), chosen from the browser, then stored on the profile.
- Spanish uses voseo and Argentine words: *resumen* (card statement), *cotización* (exchange rate), *débitos fijos*, *súper*.
- Money: `$` for pesos, `US$` for dollars, digits grouped the language's way (`$ 847.000` in Spanish, `$ 847,000` in English). Pesos show no cents; dollars show cents when there are any.
- The prompts sent to the AI are in English; the AI writes its reasons in the person's language.

# Backlog

Work that matters but isn't the current task. The source of truth is the **Expenses made simple** project in Plane (workspace `gabrieldiem`, items `EXPENSESMA-N`); this file is the local backup and mirrors it. The `backlog` skill (`.claude/skills/backlog/SKILL.md`) describes how to add, triage, pick up and close items.

Items were numbered `EXS-N` until 2026-12-08, in commits too: `EXS-N` is now `EXPENSESMA-(N+1)`.

Format: ``- [ ] `EXPENSESMA-N` **Short title** (area, size S/M/L): why it matters / what done looks like. _Added YYYY-MM-DD_``

## Decide

Product or technical decisions that are still open. If one blocks work, pick the safest default, note it here, and continue.

- [ ] `EXPENSESMA-4` **Refunds and credits** (product, M): imports skip negative amounts. Decide whether refunds should subtract from their category (and how they show in charts). _Added 2026-12-08_
- [ ] `EXPENSESMA-20` **Same date window for imported and typed purchases** (api+web, S): purchases typed by hand must fall within the last 10 years (`services/transaction_service.py` `_OLDEST_YEARS`, `DateOutOfRange`), but imports accept any date; a sample PDF of 2006–2009 statements would have been added as is. Decide whether imports apply the same window (and say so per row) or the manual limit goes. _Added 2026-12-08_
- [ ] `EXPENSESMA-24` **Keep AI spend after an account is deleted** (api+product, S): deleting an account deletes its `ai_usage` rows, so the backoffice loses those charges and stops matching the provider's bill. Decide whether usage outlives the account without the email ("deleted account"), or goes with everything as the privacy promise says today. _Added 2026-12-08_

## Later

- [ ] `EXPENSESMA-5` **Fetch exchange rates** (api, M): rates are typed by hand. Fetch the official, MEP and card rates daily (a free source such as dolarapi.com, server side) per `rate_kind`, keeping the person's own numbers when they chose "own". _Added 2026-12-08_
- [ ] `EXPENSESMA-6` **More AI providers** (api+web, M): Anthropic, Amazon Bedrock (Claude Haiku 5.5, Kimi K2.5) and Google Cloud are wired behind `AiGateway`. OpenAI's and Google's own APIs aren't: their data retention terms need an agreement first (see docs/internals/ai-and-imports.md → Adding a provider). _Added 2026-12-08_
- [ ] `EXPENSESMA-7` **Multi-page and multi-file imports** (api+web, M): one file per import, read in one request. Allow several files at once, and split very long PDFs into pages so a statement never hits the output limit. _Added 2026-12-08_
- [ ] `EXPENSESMA-9` **Undo a delete** (web, S): deleting a purchase asks with a browser confirm. Replace it with a toast that offers Undo. _Added 2026-12-08_
- [ ] `EXPENSESMA-10` **Plurals in copy** (web, S): strings like "1 purchases" read wrong. Add plural forms to the catalogs (Intl.PluralRules) for the count strings. _Added 2026-12-08_
- [ ] `EXPENSESMA-12` **Budgets** (product, M): a monthly limit per category, shown as a meter on the overview. _Added 2026-12-08_
- [ ] `EXPENSESMA-13` **Installments** (product, M): "C.03/06" purchases are separate rows today. Group installments of one purchase and show what's still to pay. _Added 2026-12-08_
- [ ] `EXPENSESMA-14` **PWA and offline** (web, M): gymbros is an installable PWA with an app-shell cache. Add `vite-plugin-pwa` once the app shape settles. _Added 2026-12-08_

## Tech debt

- [ ] `EXPENSESMA-16` **Run the e2e suite in CI** (infra, M): `make e2e` only runs locally. Start the stack in `test.yml` and run Playwright on pull requests. _Added 2026-12-08_
- [ ] `EXPENSESMA-17` **Split the JS bundle per page** (web, S): the build is one 419 KB chunk (131 KB gzipped). Lazy-load each page. _Added 2026-12-08_
- [ ] `EXPENSESMA-18` **Imports lost on a worker crash** (api, S): background reading runs in the uvicorn process. A crash mid-read leaves the import in `reading` until cleanup. Mark imports stuck in reading for over 10 minutes as failed on startup. _Added 2026-12-08_
- [ ] `EXPENSESMA-19` **The overview reads every purchase in the window** (api, S): fine for a household, but it loads up to twelve months of rows per request. Aggregate in SQL if it ever gets slow (measure first). _Added 2026-12-08_
- [ ] `EXPENSESMA-23` **Settings usage leaves out the assistant** (web, S): Settings → AI usage lists the cost by job for reading and merchants only (`SettingsPage.tsx`, UsageCard), so the assistant's cost is in the totals but not in the list. Add its row (`usage_job_assistant` exists). _Added 2026-12-08_
- [ ] `EXPENSESMA-25` **Deleting a payment method has no way back** (web, S): in Settings → Cards and accounts the × deletes at once and its purchases lose their payment method, with no confirm or undo. Categories ask twice (`OwnCategoryRow`); do the same in `PaymentMethodRow` (`SettingsPage.tsx`). _Added 2026-12-08_

## Done

- [x] `EXPENSESMA-2` **Backlog tracker**: answered 2026-12-08: the backlog lives in Plane, mirrored here (`chore/plane-backlog`).
- [x] `EXPENSESMA-3` **Deploy target**: closed 2026-12-08 in df66d08: the Portainer stack `expenses` on gd-edge-br, at expenses.gabrieldiem.com, deployed from `main`.
- [x] `EXPENSESMA-11` **Custom categories**: cancelled 2026-12-08, a duplicate of `EXPENSESMA-21`.
- [x] `EXPENSESMA-15` **Merge merchants**: closed 2026-12-08, already done in fddbac5 (merchant customization).
- [x] `EXPENSESMA-21` **Custom categories**: closed 2026-12-08 in PR #1.
- [x] `EXPENSESMA-22` **Encrypt each person's data so the operator can't read it**: skipped 2026-12-08: with Google sign-in it needs an external key store or something people must remember, and neither is wanted.
- [x] `EXPENSESMA-8` **Edit a purchase fully**: closed 2026-12-09 in `feat/edit-purchases-and-duplicates` (an Edit sheet, plus changing or deleting many at once).

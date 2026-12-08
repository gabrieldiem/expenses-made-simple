# Backlog

Work that matters but isn't the current task. The source of truth is the **Expenses made simple** project in Plane (workspace `gabrieldiem`, items `EXS-N`); this file is the local backup and mirrors it. The `backlog` skill (`.claude/skills/backlog/SKILL.md`) describes how to add, triage, pick up and close items.

Format: ``- [ ] `EXS-N` **Short title** (area, size S/M/L): why it matters / what done looks like. _Added YYYY-MM-DD_``

## Decide

Product or technical decisions that are still open. If one blocks work, pick the safest default, note it here, and continue.

- [ ] `EXS-1` **Backlog tracker** (product, S): gymbros mirrors its backlog to Plane (`GYM-N`). Create an `EXS` project in Plane and point the backlog skill at it, or keep this file as the only source. _Added 2026-12-08_
- [ ] `EXS-3` **Refunds and credits** (product, M): imports skip negative amounts. Decide whether refunds should subtract from their category (and how they show in charts). _Added 2026-12-08_
- [ ] `EXS-19` **Same date window for imported and typed purchases** (api+web, S): purchases typed by hand must fall within the last 10 years (`services/transaction_service.py` `_OLDEST_YEARS`, `DateOutOfRange`), but imports accept any date; a sample PDF of 2006–2009 statements would have been added as is. Decide whether imports apply the same window (and say so per row) or the manual limit goes. _Added 2026-12-08_

## Later

- [ ] `EXS-20` **Custom categories** (api+web, M): people want their own categories ("Cloud" for Hetzner), but the catalog is fixed (`resources/categories.json`) and the merchant model can only pick from it, so a note asking for a new category is quietly mapped to the closest one. Done looks like: create, rename and remove categories in Settings, with a color slot rule that keeps the validated palette. _Added 2026-12-08_
- [ ] `EXS-4` **Fetch exchange rates** (api, M): rates are typed by hand. Fetch the official, MEP and card rates daily (a free source such as dolarapi.com, server side) per `rate_kind`, keeping the person's own numbers when they chose "own". _Added 2026-12-08_
- [ ] `EXS-5` **More AI providers** (api+web, M): only Anthropic is wired. Add OpenAI and Google gateways behind `AiGateway` (see docs/internals/ai-and-imports.md → Adding a provider). _Added 2026-12-08_
- [ ] `EXS-6` **Multi-page and multi-file imports** (api+web, M): one file per import, read in one request. Allow several files at once, and split very long PDFs into pages so a statement never hits the output limit. _Added 2026-12-08_
- [ ] `EXS-7` **Edit a purchase fully** (web, S): the list changes the category and deletes; amount, date, note and payment method can only be changed through the API. Add an edit sheet. _Added 2026-12-08_
- [ ] `EXS-8` **Undo a delete** (web, S): deleting a purchase asks with a browser confirm. Replace it with a toast that offers Undo. _Added 2026-12-08_
- [ ] `EXS-9` **Plurals in copy** (web, S): strings like "1 purchases" read wrong. Add plural forms to the catalogs (Intl.PluralRules) for the count strings. _Added 2026-12-08_
- [ ] `EXS-10` **Custom categories** (product, M): the eight categories are fixed in resources. Let people add their own, within the eight-color palette limit (fold extras into "Other"). _Added 2026-12-08_
- [ ] `EXS-11` **Budgets** (product, M): a monthly limit per category, shown as a meter on the overview. _Added 2026-12-08_
- [ ] `EXS-12` **Installments** (product, M): "C.03/06" purchases are separate rows today. Group installments of one purchase and show what's still to pay. _Added 2026-12-08_
- [ ] `EXS-13` **PWA and offline** (web, M): gymbros is an installable PWA with an app-shell cache. Add `vite-plugin-pwa` once the app shape settles. _Added 2026-12-08_
- [ ] `EXS-14` **Merge merchants** (product, S): two descriptors can mean the same place (two branches, a renamed seller). Let people merge them in Merchant memory. _Added 2026-12-08_

## Tech debt

- [ ] `EXS-15` **Run the e2e suite in CI** (infra, M): `make e2e` only runs locally. Start the stack in `test.yml` and run Playwright on pull requests. _Added 2026-12-08_
- [ ] `EXS-16` **Split the JS bundle per page** (web, S): the build is one 419 KB chunk (131 KB gzipped). Lazy-load each page. _Added 2026-12-08_
- [ ] `EXS-17` **Imports lost on a worker crash** (api, S): background reading runs in the uvicorn process. A crash mid-read leaves the import in `reading` until cleanup. Mark imports stuck in reading for over 10 minutes as failed on startup. _Added 2026-12-08_
- [ ] `EXS-18` **The overview reads every purchase in the window** (api, S): fine for a household, but it loads up to twelve months of rows per request. Aggregate in SQL if it ever gets slow (measure first). _Added 2026-12-08_

## Done
- [x] `EXS-2` **Deploy target** (infra, M): the Portainer stack `expenses` on gd-edge-br, at expenses.gabrieldiem.com, deployed from `main` like gymbros (`chore/deploy`). _Added 2026-12-08_

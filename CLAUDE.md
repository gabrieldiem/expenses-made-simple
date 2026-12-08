# CLAUDE.md

**Expenses made simple** (repo `expense-simple`) shows a person where their money goes, with lots of charts, in more than one currency (pesos and dollars first: it's built for someone living in Argentina). Purchases come in three ways: typed in by hand, dropped in as a card statement (PDF or picture) that a small AI vision model copies into a markdown table, or the demo seed. A **merchant memory** learns what every odd card descriptor means: the AI guesses, the person confirms once, and every past and future purchase follows. The app is bilingual (English and Argentine Spanish) and works on phones and desktops.

`apps/api/CLAUDE.md` and `apps/web/CLAUDE.md` hold the rules for each app. They load automatically when you work inside that folder. Later work and technical debt live in the Expenses-made-simple project in Plane (`EXPENSESMA-N` items, through the `plane` MCP server), mirrored in `BACKLOG.md` as the local backup.

The structure and working rules copy gymbros (`gabrieldiem/gymbros`). When something isn't covered here, do what gymbros does.

## Read first

| Area | Read first |
|---|---|
| Product rules: money, rates, imports, merchant memory, the overview's numbers, i18n | [docs/PRODUCT.md](docs/PRODUCT.md) |
| Visual system and charts | [docs/DESIGN.md](docs/DESIGN.md) |
| Names to use in code, API and UI | [docs/GLOSSARY.md](docs/GLOSSARY.md) |
| The AI: imports, prompts, providers, keys, cost | [docs/internals/ai-and-imports.md](docs/internals/ai-and-imports.md) |
| Money, currencies and exchange rates | [docs/internals/money.md](docs/internals/money.md) |
| Running it in production, env vars | [docs/operations/production.md](docs/operations/production.md) |
| Look, motion and copy of the original screens | `docs/prototype/index.html` (PRODUCT.md wins where they differ) |

## How to work

1. **Plan, then build.** For anything bigger than a small fix, write a short plan (files, steps, how you'll verify it) in the conversation, not in the repo. Then carry it out without waiting. Stop only when a step needs a product decision that isn't in `docs/` or the backlog: ask, or pick the safest default and log it as a `decide` item with the `backlog` skill.
2. **Branch.** Never commit to `main`. Use `feat/<name>`, `fix/<name>`, `chore/<name>` or `docs/<name>`. One request is one branch and one PR; split only when asked.
3. **Commit progressively.** Commit each step once it works and is verified: tests green, lint clean, and for UI changes a screenshot looked at.
4. **Stay in scope.** Only change code the task needs. Anything else you notice (bugs, debt, ideas) goes to the backlog through the `backlog` skill.
5. **Hit every surface.** Before calling it done, say which of these applied:
   - **Languages:** both EN and ES, with keys in both catalogs.
   - **Sizes:** 390×844 and 1440×900 (dock and side rail).
   - **Currencies:** does it work when the overview is in dollars, and with a purchase in a currency that has no rate?
   - **The AI:** does it change what a prompt says? Then the prompt preview in Settings shows it, and the fake gateway in the api tests covers it.
   - **The way back:** every way in needs a way out (undo, delete, discard).
   - **Rollback:** does the previous image still run on the new schema?
   - **Privacy:** does it log, return or export something it shouldn't (an API key, a file, a prompt)?
   - **Docs:** does it make existing guidance wrong? (see [Documentation](#documentation))
6. **After each step**, say what could break and which tests cover it.
7. **Don't push, open PRs, merge or deploy** unless asked.

## Commands

```bash
make install     # Poetry deps for apps/api + npm deps for apps/web + pre-commit hooks
make up          # Dev stack in Docker: postgres + api (hot reload) + web (Vite); creates .env on first run
make seed        # Demo account demo@example.com with six months of spending; reset=1 rebuilds it
make down        # Stop dev and prod stacks
make test        # API tests in Docker (own expenses_test database) + web unit tests
make test-api    # API tests only
make test-web    # Web unit tests only (Vitest)
make e2e         # Rebuild the demo account, then Playwright against the running dev stack
make precommit   # black, pylint, mypy (api); eslint, prettier, tsc (web)
make prod        # Production build: api + web (nginx on :8081) + postgres
make local       # Run the api natively with --reload against the dev postgres
make migrate     # Apply Alembic migrations (inside the dev api container)
make migration m="add budgets table"   # Autogenerate a new migration
make clean       # Stop both stacks and delete their database volumes
make first-deploy   # Once: GitHub prod environment, Portainer stack, DNS and Caddy (wizard)
make smoke tag=<sha> # The pre-deploy smoke test, on images you built
```

Ports: web dev 5173, api 8080 (Swagger UI at `/api/docs`), postgres 127.0.0.1:5432, prod web 8081. All configurable in `.env`.

The `run-stack` skill describes how to start the stack and verify a change end to end.

## Where code lives

- `apps/api`: FastAPI on Python 3.13. Layers and rules are in its CLAUDE.md.
- `apps/web`: React + TypeScript + Vite, built static and served by nginx. Rules are in its CLAUDE.md.
- `.github/workflows/test.yml`: lint and tests on every push that isn't to `main`.
- `.github/workflows/deploy.yml` and `deploy/`: a push to `main` deploys to expenses.gabrieldiem.com through Portainer, like gymbros ([production](docs/operations/production.md)).
- `docs/`: product, design and glossary; `internals/` for decisions and traps; `operations/` for running it.
- `.claude/skills/`: the project skills listed below.

## Decisions that hold everywhere

- **One origin.** The browser only talks to web: nginx in production, Vite in dev. Both proxy `/api/*` to the api and keep the prefix, so there is no CORS and no API base URL to configure.
- **The api owns every number.** Totals, conversions, comparisons, recurring charges and insights are computed on the server. The web formats and draws what it gets.
- **Money is integer minor units plus a currency code**, everywhere: database, API, web. A purchase keeps the currency it was charged in; conversion happens at read time with that month's rate ([money](docs/internals/money.md)).
- **The AI copies and guesses; the code decides.** A vision model only turns a statement into a markdown table; a merchant model only guesses what a descriptor is, with a confidence. Parsing, matching, categories and amounts are checked in the api ([AI and imports](docs/internals/ai-and-imports.md)).
- **What the AI is told is visible.** The prompts are built in one place from the person's profile, rules and confirmed merchants, and Settings shows them word for word.
- **Keys, not prose.** The api sends codes and i18n keys with variables; the web renders them with `t()`. Errors look like `{"detail": {"code": "..."}}`, mapped in one place (`routes/errors.py`). The AI's one-sentence reason for a guess is the one piece of prose, written in the person's language.
- **Postgres is the only store.** Uploaded statements live in the import row until they're read, then the file is dropped.
- **Migrations must survive a rollback:** the previous image has to run on the new schema (rules in `apps/api/CLAUDE.md`).
- **Health checks mean ready and serving:** postgres answers a query over TCP, the api's `/health` runs a query (503 without the database), web serves `index.html` with the React root.
- **Config is split:** `apps/api/settings.json` holds tuning (currencies, AI defaults, overview, recurring detection), overridable by flattened uppercase env names; env vars hold secrets and infrastructure, every one listed in `.env.example`.
- **Content is data.** Categories, AI providers and their models, and the demo account are resource files in `apps/api/src/resources/`.
- **Secrets stay secret.** API keys people save are encrypted with `ENCRYPTION_SECRET` and never returned or logged. On a server reachable from the internet, set `ALLOWED_EMAILS`.
- **Privacy:** deleting the account removes everything; Download my data (`GET /api/me/export`) carries a `format` and `version`.

## Tests worth keeping

Commit a test when it:

- **pins a rule from `docs/PRODUCT.md`,** named after the rule, with its boundary cases (conversion, recurring detection, the markdown parser and descriptor matching are the heavy ones);
- **guards something load-bearing:** a key never leaking, someone else's data being a 404, an error code or response shape the web depends on;
- **or reproduces a real incident.**

Don't keep tests that repeat another's equivalence class, re-check framework validation field by field, or rebuild a whole scenario to check one facet. No new tests is a valid outcome: the PR's Verification section carries the proof.

## Commits and pull requests

- **Commit titles** follow Conventional Commits, in plain language: `fix(web): the currency picker keeps the month you were on`. Types: `feat`, `fix`, `perf`, `refactor`, `test`, `docs`, `chore`, `ci`. Scopes: `api`, `web`, `infra`, `e2e`, `docs`, `backlog`.
- **Commit bodies,** when the title isn't enough, say why, and name the backlog item (`EXPENSESMA-N`).
- **The PR body** starts with the problem in a sentence or two, then how you fixed it. Then `## Verification` (proof, screenshots), `Tests kept:` (or `none`), `## What could break`, and finally the model and harness that did the work.
- **No AI attribution in commits.** No `Co-Authored-By: Claude …` trailer and no "Generated with" line. The model and harness line at the end of a PR body is the only attribution.
- **UI changes** need before and after screenshots at 390×844 (and 1440×900 when the desktop layout changed). Never commit PR-only screenshots; they go in `apps/web/test-results/screens/` (gitignored).
- **Never commit** `.env`, secrets, API keys or real statements and purchases.

## Documentation

Most code changes need no documentation change. Agents can read the code.

- **`docs/PRODUCT.md`** holds product rules; when a rule changes, rewrite it there. `docs/DESIGN.md` is the visual system. `docs/GLOSSARY.md` defines shared vocabulary.
- **`docs/internals/`** is for decisions and their reasons that span the api and the web, and traps hard to see from the source.
- **Don't document what drifts:** no feature lists, field lists, constants or file catalogs. Rewrite a decision when it changes; don't append history.
- **Don't commit implementation plans, research notes or scratch files.**

## Skills

| Skill | Use it when |
|---|---|
| `backlog` | You notice something out of scope, the user says "pick something from the backlog", or they added items in Plane |
| `run-stack` | Starting the app, checking a change end to end, taking UI screenshots |
| `new-feature` | Adding a feature that spans DB → service → route → web → i18n |

Plugin skills worth reaching for: `dataviz` before any chart change; `claude-api` before touching `clients/anthropic_client.py` or prompts; `code-review` / `simplify` before calling a phase done.

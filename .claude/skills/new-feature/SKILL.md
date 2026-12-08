---
name: new-feature
description: Checklist for adding an expense-simple feature end to end (DB table, migration, service, route, API models, web hook, screen, i18n in EN and ES, tests). Use when building any feature that touches both apps/api and apps/web, or a new product rule.
---

# New feature, end to end

Read the relevant part of `docs/PRODUCT.md` first, and the prototype screen in `docs/prototype/index.html` for look and copy. Use the names from `docs/GLOSSARY.md`.

Commit after each numbered block once it's verified.

## 1. API: data

- [ ] Table(s) in `apps/api/src/db/tables/` (UTC timestamps, `user_id` with an index, money as `amount_minor` + `currency`).
- [ ] `make migration m="…"`. Read the generated migration; it must let the previous image run (nullable or server default). `make migrate`.
- [ ] Repository methods (all SQL lives here); every lookup takes the user id.

## 2. API: rules

- [ ] Pure rules in their own module under `services/` with unit tests first: pass `today`, rates and settings in.
- [ ] Service with dependencies injected through the constructor. Domain exceptions, never `HTTPException`.
- [ ] Tunable numbers in `settings.json` with defaults in `settings.py`.
- [ ] Touches the AI? Go through `AiGateway`, build prompts in `services/prompts.py`, and cover it with the `ai` fixture.

## 3. API: HTTP

- [ ] Pydantic models in `apps/api/src/models/`; money as integer minor units.
- [ ] Router in `apps/api/src/routes/`, mounted in `main.py`. New error codes mapped in `routes/errors.py`.
- [ ] Anything user-visible goes out as a code or `{key, vars}`, never prose.
- [ ] `tests/application/` test: happy path, someone else's data → 404, signed out → 401, invalid input → 422.

## 4. Web

- [ ] Types in `src/api/types.ts` and a hook in `src/api/hooks.ts` (invalidate what it changes).
- [ ] Page or component in `src/features/<page>/`, styled with tokens, following `docs/DESIGN.md`. Charts follow the `dataviz` skill.
- [ ] Every string through `t()`, keys in **both** `en.ts` and `es.ts` (Argentine Spanish).
- [ ] Loading, empty and error states.
- [ ] Vitest test for logic-bearing components, with `mockApi`.

## 5. Verify and wrap up

- [ ] `run-stack` skill: tests, lint, build, screenshots at 390×844 and 1440×900 in EN and ES, in pesos and in dollars.
- [ ] Docs only where `CLAUDE.md` → Documentation calls for them.
- [ ] Out-of-scope findings go to `BACKLOG.md`.
- [ ] Hit every surface (the list in `CLAUDE.md` → How to work) and say which applied.

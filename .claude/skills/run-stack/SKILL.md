---
name: run-stack
description: Start the expense-simple stack (postgres + FastAPI api + React web) and verify a change end to end, including Playwright screenshots at phone and desktop sizes. Use when asked to run, start, test, check or screenshot the app, or before committing a UI change.
---

# Run and verify expense-simple

## Start

```bash
cp -n .env.example .env        # first time only, then fill in the REPLACE_ values
make up                        # postgres + api (:8080, --reload) + web (:5173, vite)
make seed                      # demo account; sign in at /login as demo@example.com (no password)
```

- API docs: http://localhost:5173/api/docs. Health: `curl -s localhost:5173/api/health`
- Web: http://localhost:5173 (Vite proxies `/api` to the api)
- Production-like check: `make prod`, then http://localhost:8081
- Natively instead of Docker: `docker compose -f docker-compose-dev.yaml up -d postgres`, then `make local` and `cd apps/web && npm run dev`.

Reading a real statement needs an Anthropic key, in Settings or as `ANTHROPIC_API_KEY` in `.env`. Without one, imports fail with "no key yet", which is also worth checking.

## Verify a change

| Changed | Run |
|---|---|
| api code | `make test-api` (or `cd apps/api && poetry run pytest -q path/to/test.py` with `.env` loaded) + `make precommit` |
| DB schema | `make migration m="…"`, review it, `make migrate`, then the api tests |
| web code | `make test-web` + `cd apps/web && npm run lint && npm run build` |
| any UI | screenshots (below), and actually look at them |
| a whole flow | `make e2e` |

## Screenshots

`make e2e` writes full-page shots of every page at 390×844 and 1440×900 to `apps/web/test-results/screens/` (gitignored). For a one-off, a Playwright script that signs in through `/login` as `demo@example.com` works the same way. Check:

- `document.documentElement.scrollWidth` equals the viewport width (no sideways scroll)
- no console errors or page errors
- both languages (Settings → App language), and the overview in dollars (top bar)
- the chart rules in `docs/DESIGN.md`

## Stop

```bash
make down
```

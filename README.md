# Expenses made simple

See where your money goes, in pesos and dollars. Drop in a card statement (PDF, screenshot or photo) and a small AI vision model copies it into a table; a **merchant memory** learns what each odd descriptor on your card means, so you confirm a merchant once and every purchase follows. Lots of charts, smooth motion, English and Spanish, phone and desktop.

- Try the original prototype: open `docs/prototype/index.html` in a browser.
- Product rules: [docs/PRODUCT.md](docs/PRODUCT.md)
- Design system: [docs/DESIGN.md](docs/DESIGN.md)
- Backlog and tech debt: the Expenses-made-simple project in Plane (`EXPENSESMA-N` items), mirrored in [BACKLOG.md](BACKLOG.md)
- Working on the code (people and Claude): [CLAUDE.md](CLAUDE.md)

Stack: FastAPI (Python 3.13) + Postgres in `apps/api`, React + TypeScript (Vite) served by nginx in `apps/web`, Docker Compose for dev and prod. The AI is Anthropic's Claude (Haiku 5.5 by default) through the official SDK, with your own API key.

## What's in it

- **Overview**: the month's total against the same days of last month, a running line, stat tiles with sparklines, insights (what moved, what's unsorted, where the month is heading), donuts by currency, card, fixed vs everyday, who identified it, by category and top merchants, month by month, a calendar heatmap, weekday rhythm and recurring charges. Any month, in any currency.
- **Transactions**: search, filter by category, change one purchase's category, delete.
- **Import**: drop a statement anywhere; watch it read, matched against memory and guessed by the AI; untick what you don't want and add it.
- **Merchant memory**: the guesses waiting for you, least sure first, and everything memory knows.
- **You & settings**: profile (it goes into the prompts), main currency and monthly exchange rates, model per job and your API key, rules you teach the AI, cards, download or delete your data, and the exact prompts the AI gets.
- **Add expense** from anywhere (button or **N**), in any currency.

## Set up

You need **Docker** with Compose v2. For running things outside Docker you also need Python 3.13 with Poetry and Node 26+.

```bash
cp .env.example .env    # replace the REPLACE_ values (make up copies it for you the first time)
make install            # optional: local deps for editors and the pre-commit hooks
```

## Run it

```bash
make up                 # dev stack: web http://localhost:5173, API docs http://localhost:5173/api/docs
make seed               # demo account with six months of spending; sign in at /login as demo@example.com
make seed reset=1       # rebuild the demo account
make down               # stop everything
```

To read real statements, open **You & settings → AI model** and paste an Anthropic API key (or set `ANTHROPIC_API_KEY` in `.env` for everyone on the server). Get one at https://platform.claude.com/settings/keys.

## Test it

```bash
make test               # api tests in Docker (own expenses_test database) + web unit tests
make e2e                # Playwright against the running dev stack (npx playwright install chromium first)
make precommit          # black, pylint, mypy, eslint, prettier, tsc
```

## Production

```bash
make prod               # api + postgres + nginx serving the built web app on http://localhost:8081
```

See [docs/operations/production.md](docs/operations/production.md) for the environment it needs.

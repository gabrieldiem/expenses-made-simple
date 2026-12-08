# Reading eval

Statement text as the PDF text extractor produces it (`*.txt`), and the purchases a perfect
reading finds in it (`*.json`: date, descriptor, currency, amount in minor units). Payments,
refunds, balances, taxes, fees and income are not purchases.

Run it against the real model. It bills `ANTHROPIC_API_KEY`, the one in `.env` if you don't
set another (about US$ 0.002 for the three cases), so it only runs with `--spend`:

```bash
cd apps/api/src && poetry run python cli.py eval-reading --spend
```

It sends this fake data only, never anything from the database. Add a case for every statement
layout that reads badly; change the prompt in `services/prompts.py`, re-run, and keep the change
only if no case gets worse.

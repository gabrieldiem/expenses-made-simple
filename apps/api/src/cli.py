"""Operator commands. Run from the api's src directory (in the container: /app).

python cli.py migrate                 # what the production image runs on start
python cli.py seed-demo [--reset]     # the demo account (demo@example.com), never in production
python cli.py eval-reading --spend    # score the reading prompt (bills the server's key)
"""

import argparse
import asyncio
import sys
from decimal import Decimal

from db.migrate import run_migrations
from dependencies import ai_defaults, ai_gateways, build_demo_seed, session_factory, settings
from services.ai_types import AiCall
from services.catalog import provider
from services.markdown_table import parse_table
from services.prompts import ProfileFacts, reading_prompt, render
from services.reading_eval import load_cases, score
from services.tabular import Context


async def seed_demo(reset: bool) -> str:
    """Create the demo account and history; report what happened."""
    async with session_factory() as session, session.begin():
        service = build_demo_seed(session)
        if reset:
            await service.reset()
        result = await service.seed()
    if not result.created:
        return f"Demo account {result.email} already exists (seed-demo --reset rebuilds it)"
    return f"Demo account {result.email}: {result.purchases} purchases. Sign in at /login."


async def eval_reading(api_key: str) -> str:
    """Read every eval case with the real prompt, model and parser; report how each did."""
    offered = provider(settings.ai_provider)
    model = offered.model(settings.ai_model) if settings.ai_model else offered.models[0]
    call = AiCall(api_key, model.id, settings.ai_reading_max_tokens, "low")
    facts = ProfileFacts(
        "Demo",
        "Buenos Aires, Argentina",
        "Spanish",
        "Visa Galicia, Mastercard BBVA",
        "",
        "es",
        "ARS",
        ("USD", "EUR", "BRL"),
    )
    system = render(reading_prompt(facts))
    gateway = ai_gateways[f"{settings.ai_provider}:{model.api}"]
    lines, total_cost = [
        f"{'case':<24} recall  precision  descriptors  tokens in/out   US$"
    ], Decimal(0)
    for case in load_cases():
        reply = await gateway.read_statement(call, case.text, system)
        rows = parse_table(reply.value, Context(case.today, "ARS", settings.currencies)).rows
        result = score(case, rows)
        cost = model.prices.cost(reply.usage.input_tokens, reply.usage.output_tokens)
        total_cost += cost
        lines.append(
            f"{case.name:<24} {result.recall:>6.0%}  {result.precision:>9.0%}  "
            f"{result.exact_descriptors:>5}/{result.matched:<5}  "
            f"{reply.usage.input_tokens:>6}/{reply.usage.output_tokens:<6}  {cost:.5f}"
        )
    lines.append(f"{model.label}, total US$ {total_cost:.5f}")
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="expense-simple operator commands")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="Upgrade the database, unless it is already ahead")
    seed = commands.add_parser(
        "seed-demo", help="Create the demo account with history (not in prod)"
    )
    seed.add_argument("--reset", action="store_true", help="Delete the demo account first")
    evaluate = commands.add_parser("eval-reading", help="Score the reading prompt (bills the key)")
    evaluate.add_argument(
        "--spend", action="store_true", help="Really call the model, on the server's key"
    )
    return parser


def main(argv: list[str]) -> int:
    """Entry point. Returns the process exit code."""
    args = _parser().parse_args(argv)
    if args.command == "migrate":
        run_migrations()
        return 0
    if args.command == "eval-reading":
        # settings loads .env, so a key is usually there: only --spend says to bill it.
        if not args.spend:
            print(
                "This calls the model on the server's key. Add --spend to run it.", file=sys.stderr
            )
            return 1
        api_key = ai_defaults().server_keys.get(settings.ai_provider, "")
        if not api_key:
            print(
                f"No server key for {settings.ai_provider} (it sends only the fake cases).",
                file=sys.stderr,
            )
            return 1
        print(asyncio.run(eval_reading(api_key)))
        return 0
    if settings.app_env == "production":
        print("Refusing to seed the demo account in production.", file=sys.stderr)
        return 1
    print(asyncio.run(seed_demo(args.reset)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

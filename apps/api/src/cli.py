"""Operator commands. Run from the api's src directory (in the container: /app).

python cli.py migrate                 # what the production image runs on start
python cli.py seed-demo [--reset]     # the demo account (demo@example.com), never in production
"""

import argparse
import asyncio
import sys

from db.migrate import run_migrations
from dependencies import build_demo_seed, session_factory, settings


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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="expense-simple operator commands")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="Upgrade the database, unless it is already ahead")
    seed = commands.add_parser(
        "seed-demo", help="Create the demo account with history (not in prod)"
    )
    seed.add_argument("--reset", action="store_true", help="Delete the demo account first")
    return parser


def main(argv: list[str]) -> int:
    """Entry point. Returns the process exit code."""
    args = _parser().parse_args(argv)
    if args.command == "migrate":
        run_migrations()
        return 0
    if settings.app_env == "production":
        print("Refusing to seed the demo account in production.", file=sys.stderr)
        return 1
    print(asyncio.run(seed_demo(args.reset)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Entry point of the `clipcite` command."""

import argparse
import os
import sys
from collections.abc import Sequence
from importlib.metadata import version

from clipcite.db.migrate import apply_migrations


def _print_version(_: argparse.Namespace) -> int:
    sys.stdout.write(f"{version('clipcite')}\n")
    return 0


def _migrate(_: argparse.Namespace) -> int:
    dsn = os.environ.get("CLIPCITE_DSN")
    if not dsn:
        sys.stderr.write("clipcite: CLIPCITE_DSN is not set; export it from .env\n")
        return 2
    for name in apply_migrations(dsn):
        sys.stdout.write(f"applied {name}\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clipcite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("version", help="print the installed clipcite version").set_defaults(
        run=_print_version
    )
    db_commands = commands.add_parser("db", help="manage the database").add_subparsers(
        dest="db_command", required=True
    )
    db_commands.add_parser("migrate", help="apply pending migrations").set_defaults(run=_migrate)
    args = parser.parse_args(argv)
    result: int = args.run(args)
    return result

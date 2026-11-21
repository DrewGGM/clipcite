"""Entry point of the `clipcite` command."""

import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version


def _print_version(_: argparse.Namespace) -> int:
    sys.stdout.write(f"{version('clipcite')}\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clipcite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("version", help="print the installed clipcite version").set_defaults(
        run=_print_version
    )
    args = parser.parse_args(argv)
    result: int = args.run(args)
    return result

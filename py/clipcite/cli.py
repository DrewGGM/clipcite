"""Entry point of the `clipcite` command."""

import argparse
import os
import sys
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

from clipcite.db.migrate import apply_migrations
from clipcite.index.bundle import BundleError
from clipcite.index.load import load_video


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


def _load(args: argparse.Namespace) -> int:
    dsn = os.environ.get("CLIPCITE_DSN")
    if not dsn:
        sys.stderr.write("clipcite: CLIPCITE_DSN is not set; export it from .env\n")
        return 2
    try:
        video_id = load_video(dsn, args.bundle_dir)
    except BundleError as error:
        sys.stderr.write(f"clipcite: rejected {args.bundle_dir}: {error}\n")
        return 1
    sys.stdout.write(f"loaded video {video_id} from {args.bundle_dir}\n")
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
    index_commands = commands.add_parser("index", help="manage the index").add_subparsers(
        dest="index_command", required=True
    )
    load = index_commands.add_parser("load", help="load a video bundle, replacing earlier loads")
    load.add_argument("bundle_dir", type=Path, help="directory with video.json, slides.json, ...")
    load.set_defaults(run=_load)
    args = parser.parse_args(argv)
    result: int = args.run(args)
    return result

"""Fail when a tracked file is media, a transcript or an index dump (ADR-0004).

Runs from the repository root: `uv run python scripts/check_no_media.py`.
"""

import subprocess
import sys
from collections.abc import Iterable
from pathlib import PurePosixPath

BLOCKED_SUFFIXES = (".mp4", ".mkv", ".webm", ".wav", ".mp3", ".m4a", ".srt", ".vtt", ".sql.gz")
TRANSCRIPT_NAME = "transcript.json"
SYNTHETIC_FIXTURES = "py/tests/fixtures/"


def _is_blocked(path: str) -> bool:
    if path.lower().endswith(BLOCKED_SUFFIXES):
        return True
    return PurePosixPath(path).name == TRANSCRIPT_NAME and not path.startswith(SYNTHETIC_FIXTURES)


def blocked_files(paths: Iterable[str]) -> list[str]:
    return [path for path in paths if _is_blocked(path)]


def _tracked_files() -> list[str]:
    # -z keeps paths verbatim: git would otherwise quote names with non-ASCII characters.
    listing = subprocess.run(  # noqa: S603 -- fixed argv, no external input
        ["git", "ls-files", "-z"],  # noqa: S607 -- git comes from the developer's PATH
        capture_output=True,
        check=True,
    ).stdout
    return [path for path in listing.decode("utf-8").split("\0") if path]


def main() -> int:
    found = blocked_files(_tracked_files())
    for path in found:
        sys.stderr.write(f"versioned media, transcript or dump: {path}\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

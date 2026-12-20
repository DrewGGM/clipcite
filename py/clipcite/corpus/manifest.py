"""The public corpus manifest and its license gate (ADR-0004).

ADR-0004 lets a video into the public corpus only through an entry in
`corpora/public/manifest.yaml` that names its source, a license from the allowed list, the
attribution that license asks for, where the license was read and when. Indexing does not read
the manifest yet (docs/open-questions.md, T-013). `check_manifest` lists every problem instead of
stopping at the first, so one run shows everything an entry is missing.
"""

import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from clipcite.index.bundle import SLUG

# Licenses that allow derived works and commercial use (ADR-0004). PD is the public domain.
ALLOWED_LICENSES = frozenset({"CC-BY-4.0", "CC-BY-3.0", "CC0-1.0", "PD"})
ENTRY_FIELDS = (
    "slug",
    "course",
    "title",
    "source_url",
    "license",
    "attribution",
    "license_evidence",
    "checked_on",
    "duration_s",
)
# A license check older than this is checked again: sources change their terms.
MAX_CHECK_AGE = timedelta(days=180)
_TEXT_FIELDS = ("course", "title", "attribution", "license_evidence")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# urlsplit lowercases the host; anything else (a backslash, a percent sign) is refused.
_HOST = re.compile(r"[a-z0-9.-]+|\[[0-9a-f:.]+\]")
# Letters by category that render as nothing: Hangul fillers and the blank braille pattern.
_BLANK_GLYPHS = frozenset("\u115f\u1160\u3164\uffa0\u2800")
# Problems about the file as a whole are reported against this name.
MANIFEST = "manifest"


@dataclass(frozen=True)
class Problem:
    video: str
    field: str
    reason: str

    def __str__(self) -> str:
        return f"{self.video}: {self.field}: {self.reason}"


class _RepeatedKeyError(yaml.YAMLError):
    def __init__(self, key: object, line: int) -> None:
        super().__init__(f"{key} repeated at line {line}")
        self.key, self.line = key, line


class _ManifestLoader(yaml.SafeLoader):
    """Safe YAML with two changes: dates stay text, so an impossible date is a problem of its
    entry rather than a parse error of the file, and a repeated key is an error instead of
    silently keeping the last value (a reader could see one license and the gate another)."""

    yaml_implicit_resolvers = {
        first: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:timestamp"]
        for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        self.flatten_mapping(node)
        seen: set[str] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                continue
            if key in seen:
                raise _RepeatedKeyError(key, key_node.start_mark.line + 1)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def check_manifest(path: Path) -> list[Problem]:
    try:
        raw = yaml.load(path.read_text(encoding="utf-8"), Loader=_ManifestLoader)  # noqa: S506 -- a SafeLoader subclass
    except _RepeatedKeyError as error:
        return [Problem(MANIFEST, str(error.key), f"repeated at line {error.line}")]
    # RecursionError: nesting deeper than the parser's stack.
    except (yaml.YAMLError, RecursionError):
        return [Problem(MANIFEST, "-", "not valid YAML")]
    except (OSError, UnicodeDecodeError):
        return [Problem(MANIFEST, "-", "cannot read the file as UTF-8 text")]
    videos = raw.get("videos") if isinstance(raw, dict) else None
    if not isinstance(videos, list) or not videos:
        return [Problem(MANIFEST, "videos", "expected a non-empty list of entries")]
    today = datetime.now(UTC).date()
    problems: list[Problem] = []
    seen: set[str] = set()
    for n, entry in enumerate(videos):
        problems += _check_entry(entry, n, today, seen)
    return problems


def _name(entry: dict[object, object], n: int) -> str:
    slug = entry.get("slug")
    return slug if isinstance(slug, str) and SLUG.fullmatch(slug) else f"videos[{n}]"


def _check_entry(entry: object, n: int, today: date, seen: set[str]) -> list[Problem]:
    if not isinstance(entry, dict):
        return [Problem(f"videos[{n}]", "-", "expected a mapping")]
    video = _name(entry, n)
    problems = [
        Problem(video, str(key), "unknown field") for key in entry if key not in ENTRY_FIELDS
    ]
    problems += [Problem(video, key, "missing") for key in ENTRY_FIELDS if entry.get(key) is None]
    problems += _check_values(entry, video, today)
    if video in seen:
        problems.append(Problem(video, "slug", "duplicate"))
    seen.add(video)
    return problems


def _visible(value: object) -> bool:
    """Text with at least one letter, digit, punctuation mark or symbol that shows: blank
    characters such as a zero-width space or a Hangul filler would make an attribution that
    nobody sees."""
    return isinstance(value, str) and any(
        unicodedata.category(ch)[0] in "LNPS"
        and unicodedata.category(ch) != "Co"
        and ch not in _BLANK_GLYPHS
        for ch in value
    )


def _is_web_url(value: object) -> bool:
    """An http or https URL to a host written in plain ASCII, without user info or a backslash,
    either of which can make a link look like it goes to another host."""
    if not isinstance(value, str) or not value.isascii() or not value.isprintable() or " " in value:
        return False
    try:
        parts = urlsplit(value)
        host, _ = parts.hostname, parts.port
    # A bracketed host that is not an IPv6 address, or a port that is not a number.
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https")
        and host is not None
        and _HOST.fullmatch(host) is not None
        and parts.username is None
        and parts.password is None
    )


def _check_values(entry: dict[object, object], video: str, today: date) -> list[Problem]:
    problems = []
    slug, license_id = entry.get("slug"), entry.get("license")
    if slug is not None and video != slug:
        problems.append(Problem(video, "slug", f"expected a slug ({SLUG.pattern})"))
    for key in _TEXT_FIELDS:
        if entry.get(key) is not None and not _visible(entry[key]):
            problems.append(Problem(video, key, "expected visible text"))
    url = entry.get("source_url")
    if url is not None and not _is_web_url(url):
        problems.append(Problem(video, "source_url", "expected an http or https URL to a host"))
    if license_id is not None and (
        not isinstance(license_id, str) or license_id not in ALLOWED_LICENSES
    ):
        problems.append(Problem(video, "license", f"not one of {sorted(ALLOWED_LICENSES)}"))
    problems += _check_date(entry.get("checked_on"), video, today)
    duration = entry.get("duration_s")
    valid = (
        isinstance(duration, int | float)
        and not isinstance(duration, bool)
        # A huge YAML integer is exact but overflows math.isfinite.
        and (isinstance(duration, int) or math.isfinite(duration))
        and duration > 0
    )
    if duration is not None and not valid:
        problems.append(Problem(video, "duration_s", "expected a positive number of seconds"))
    return problems


def _parse_date(value: object) -> date | None:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    # The pattern lets through dates that do not exist, such as 2026-02-30.
    except ValueError:
        return None


def _check_date(value: object, video: str, today: date) -> list[Problem]:
    if value is None:
        return []
    checked = _parse_date(value)
    if checked is None:
        return [Problem(video, "checked_on", "expected a date (YYYY-MM-DD)")]
    if checked > today:
        return [Problem(video, "checked_on", "in the future")]
    if today - checked > MAX_CHECK_AGE:
        return [Problem(video, "checked_on", f"older than {MAX_CHECK_AGE.days} days")]
    return []

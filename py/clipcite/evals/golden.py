"""Golden sets: one JSON line per question (docs/evaluation-plan.md, 3.4) and the checks of
`clipcite-eval validate` and `freeze-splits`.

A split is decided per class, not per question (3.5, rule 5): `SPLITS.lock` maps every class
`<corpus>/<video>` of a frozen corpus to `dev` or `test`, with a SHA-256 fingerprint of that map.
The fingerprint catches a hand edit, not a deliberate one: the history of the versioned lock is
what shows a split that moved.
"""

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, TypeGuard

import yaml

from clipcite.evals.metrics import Span
from clipcite.index.bundle import SLUG

FIELDS = (
    "id",
    "corpus",
    "split",
    "type",
    "paraphrase_level",
    "question",
    "video",
    "gold_spans",
    "gold_slide_idx",
    "reference_answer",
    "labeled_on",
    "notes",
)
QUESTION_TYPES = ("factual", "donde", "visual", "prerrequisito", "sin_respuesta")
UNANSWERABLE = "sin_respuesta"
PARAPHRASE_LEVELS = ("literal", "parafrasis")
SPLITS = ("dev", "test")
# Labeling rule of docs/evaluation-plan.md, 3.5: a gold span lasts at least 10 s.
MIN_SPAN_S = 10.0
# The longest question POST /v1/ask accepts (api/openapi.yaml).
MAX_QUESTION_CHARS = 500
LOCK_NAME = "SPLITS.lock"


class GoldenError(ValueError):
    """A golden set or its lock breaks a rule; `problems` lists every one."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class GoldenItem:
    id: str
    corpus: str
    split: str
    type: str
    paraphrase_level: str
    question: str
    video: str
    gold_spans: tuple[Span, ...]
    gold_slide_idx: int | None
    reference_answer: str
    labeled_on: date
    notes: str
    line: int = field(default=0, compare=False)

    @property
    def video_key(self) -> str:
        return f"{self.corpus}/{self.video}"


def load_golden(path: Path) -> list[GoldenItem]:
    """Every question of `path`; raises `GoldenError` listing each line that breaks the schema."""
    items, problems = parse_golden(path)
    if problems:
        raise GoldenError(problems)
    return items


def parse_golden(path: Path) -> tuple[list[GoldenItem], list[str]]:
    """The valid questions of `path` and a problem for each invalid line, in line order."""
    items: list[GoldenItem] = []
    problems: list[str] = []
    today = datetime.now(UTC).date()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        item, found = _parse_line(line, number, today)
        if item is not None:
            items.append(item)
        problems += found
    return items, problems


def check_items(
    items: Sequence[GoldenItem], durations: Mapping[tuple[str, str], float]
) -> list[str]:
    """Rules across lines: unique ids, known videos, spans inside the video, one split per class.

    `durations` maps `(corpus, video)` to the length of the video in seconds.
    """
    problems = _repeated_ids(items)
    for item in items:
        duration = durations.get((item.corpus, item.video))
        if duration is None:
            problems.append(f"{item.id}: video {item.video_key} has no known duration")
            continue
        problems += [
            f"{item.id}: span [{start}, {end}] ends after the video, which lasts {duration} s"
            for start, end in item.gold_spans
            if end > duration
        ]
    _, split_problems = _class_splits(items)
    return problems + split_problems


def check_splits(items: Sequence[GoldenItem], lock_path: Path) -> None:
    """Every question of a corpus in the lock is in the split the lock gives its class."""
    locked = _read_lock(lock_path)
    corpora = {key.split("/", 1)[0] for key in locked}
    problems = []
    for item in items:
        if item.corpus not in corpora:
            continue
        split = locked.get(item.video_key)
        if split is None:
            problems.append(f"{item.id}: class {item.video_key} is not in {LOCK_NAME}")
        elif split != item.split:
            problems.append(
                f"{item.id}: split {item.split}, but {LOCK_NAME} has {item.video_key} in {split}"
            )
    if problems:
        raise GoldenError(problems)


def freeze_splits(items: Sequence[GoldenItem], lock_path: Path) -> None:
    """Writes the split of each class of `items` to the lock; a frozen class never moves."""
    splits, problems = _class_splits(items)
    if problems:
        raise GoldenError(problems)
    locked = _read_lock(lock_path) if lock_path.exists() else {}
    moved = [
        f"{key}: frozen in {locked[key]}, not {split}"
        for key, split in sorted(splits.items())
        if locked.get(key, split) != split
    ]
    if moved:
        raise GoldenError(moved)
    merged = dict(sorted({**locked, **splits}.items()))
    body = {"sha256": _fingerprint(merged), "splits": merged}
    lock_path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def manifest_durations(manifest: Path, corpus: str) -> dict[tuple[str, str], float]:
    """Durations of the videos listed in a corpus manifest; its other fields are the gate's job."""
    entries = yaml.safe_load(manifest.read_text(encoding="utf-8"))["videos"]
    return {
        (corpus, str(entry["slug"])): float(entry["duration_s"])
        for entry in entries
        if isinstance(entry, dict) and _is_number(entry.get("duration_s"))
    }


def bundle_durations(bundles: Path, corpus: str, videos: set[str]) -> dict[tuple[str, str], float]:
    """Durations from `<bundles>/<video>/video.json`, for the videos that have one.

    Raises `ValueError` naming a `video.json` that is not JSON.
    """
    durations = {}
    for video in videos:
        meta = bundles / video / "video.json"
        if not SLUG.fullmatch(video) or not meta.is_file():
            continue
        try:
            body = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError as error:
            raise ValueError(f"{meta} is not JSON: {error}") from error
        value = body.get("duration_s") if isinstance(body, dict) else None
        if _is_number(value):
            durations[(corpus, video)] = float(value)
    return durations


def _parse_line(line: str, number: int, today: date) -> tuple[GoldenItem | None, list[str]]:
    where = f"line {number}"
    try:
        row = json.loads(line, object_pairs_hook=_no_repeated_keys)
    except ValueError as error:
        return None, [f"{where}: not a JSON object: {error}"]
    if not isinstance(row, dict):
        return None, [f"{where}: not a JSON object"]
    if isinstance(row.get("id"), str) and row["id"]:
        where = f"{where} ({row['id']})"
    problems = [f"{where}: missing field {name}" for name in FIELDS if name not in row]
    problems += [f"{where}: unknown field {name}" for name in row if name not in FIELDS]
    if problems:
        return None, problems
    problems = [f"{where}: {message}" for message in _field_problems(row, today)]
    if problems:
        return None, problems
    spans = tuple((float(start), float(end)) for start, end in row["gold_spans"])
    labeled_on = date.fromisoformat(row["labeled_on"])
    values = {name: row[name] for name in FIELDS} | {"gold_spans": spans, "labeled_on": labeled_on}
    return GoldenItem(**values, line=number), []


def _field_problems(row: dict[str, Any], today: date) -> list[str]:
    problems = [
        f"{name}: must be one of {', '.join(allowed)}"
        for name, allowed in (
            ("split", SPLITS),
            ("type", QUESTION_TYPES),
            ("paraphrase_level", PARAPHRASE_LEVELS),
        )
        if row[name] not in allowed
    ]
    problems += [
        f"{name}: must be a slug" for name in ("corpus", "video") if not _is_slug(row[name])
    ]
    problems += [
        f"{name}: must be text"
        for name in ("reference_answer", "notes")
        if not isinstance(row[name], str)
    ]
    if not isinstance(row["id"], str) or not row["id"] or row["id"] != "".join(row["id"].split()):
        problems.append("id: must be non-empty text without spaces")
    question = row["question"]
    if not isinstance(question, str) or not question.strip() or len(question) > MAX_QUESTION_CHARS:
        problems.append(
            f"question: must be non-empty text of at most {MAX_QUESTION_CHARS} characters"
        )
    if _parse_date(row["labeled_on"], today) is None:
        problems.append("labeled_on: must be a past or present date as YYYY-MM-DD")
    return problems + _answer_problems(row)


def _answer_problems(row: dict[str, Any]) -> list[str]:
    spans, slide = row["gold_spans"], row["gold_slide_idx"]
    problems = []
    if not isinstance(spans, list) or not all(_is_span(span) for span in spans):
        problems.append(
            f"gold_spans: must be a list of [start, end] in seconds, 0 <= start, "
            f"at least {MIN_SPAN_S:g} s long"
        )
    elif row["type"] == UNANSWERABLE and spans:
        problems.append(f"gold_spans: must be empty for a {UNANSWERABLE} question")
    elif row["type"] != UNANSWERABLE and not spans:
        problems.append("gold_spans: an answerable question needs at least one span")
    if slide is not None and (not _is_index(slide) or row["type"] == UNANSWERABLE):
        problems.append(f"gold_slide_idx: must be null or a slide index (null for {UNANSWERABLE})")
    return problems


def _is_span(value: object) -> bool:
    if not isinstance(value, list) or len(value) != 2 or not all(map(_is_number, value)):
        return False
    start, end = float(value[0]), float(value[1])
    return start >= 0.0 and end - start >= MIN_SPAN_S


def _is_number(value: object) -> TypeGuard[int | float]:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # an int too large for a float
        return False


def _is_index(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_slug(value: object) -> bool:
    return isinstance(value, str) and SLUG.fullmatch(value) is not None


def _parse_date(value: object, today: date) -> date | None:
    if not isinstance(value, str) or len(value) != len("YYYY-MM-DD"):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed <= today else None


def _no_repeated_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for key, value in pairs:
        if key in row:
            raise ValueError(f"repeated key {key!r}")
        row[key] = value
    return row


def _repeated_ids(items: Sequence[GoldenItem]) -> list[str]:
    first: dict[str, int] = {}
    problems = []
    for item in items:
        if item.id in first:
            problems.append(f"{item.id}: id repeated on lines {first[item.id]} and {item.line}")
        else:
            first[item.id] = item.line
    return problems


def _class_splits(items: Sequence[GoldenItem]) -> tuple[dict[str, str], list[str]]:
    by_class: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for item in items:
        by_class[item.video_key][item.split].append(item.id)
    splits, problems = {}, []
    for key, ids in sorted(by_class.items()):
        if len(ids) > 1:
            listed = "; ".join(f"{split}: {', '.join(ids[split])}" for split in sorted(ids))
            problems.append(f"{key}: one class with questions in more than one split ({listed})")
        else:
            splits[key] = next(iter(ids))
    return splits, problems


def _read_lock(lock_path: Path) -> dict[str, str]:
    try:
        body = json.loads(lock_path.read_text(encoding="utf-8"))
        splits, fingerprint = body["splits"], body["sha256"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise GoldenError([f"{LOCK_NAME}: cannot read {lock_path}: {error!r}"]) from error
    valid = isinstance(splits, dict) and all(
        isinstance(key, str) and value in SPLITS for key, value in splits.items()
    )
    if not valid or fingerprint != _fingerprint(splits):
        raise GoldenError(
            [
                f"{LOCK_NAME}: the fingerprint does not match its splits; "
                "change it only with freeze-splits"
            ]
        )
    return {str(key): str(value) for key, value in splits.items()}


def _fingerprint(splits: Mapping[str, str]) -> str:
    canonical = json.dumps(splits, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

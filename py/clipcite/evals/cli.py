"""Entry point of the `clipcite-eval` command."""

import argparse
import json
import shlex
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any
from urllib.parse import urlsplit

import yaml

from clipcite.evals.client import Service, ServiceError
from clipcite.evals.golden import (
    LOCK_NAME,
    GoldenError,
    GoldenItem,
    bundle_durations,
    check_items,
    check_splits,
    freeze_splits,
    manifest_durations,
    parse_golden,
)
from clipcite.evals.metrics import Span, is_hit, recall_at_k
from clipcite.evals.report import VariantResult, markdown_report, summary_line

SUITES_FILE = Path("evals/suites.yaml")
GATED_METRICS = {"recall_at_1"}
# The variant the service runs when the request names none.
SERVED = "served"


class SuiteError(Exception):
    """The suite or its golden set cannot be read."""


@dataclass(frozen=True)
class Question:
    type: str
    question: str
    video: str
    gold_spans: list[Span]


@dataclass(frozen=True)
class Suite:
    name: str
    corpus: str
    gate: dict[str, float]
    questions: list[Question]


def load_suite(name: str) -> Suite:
    """Reads suite `name` from evals/suites.yaml, relative to the working directory."""
    try:
        entry = yaml.safe_load(SUITES_FILE.read_text(encoding="utf-8"))["suites"][name]
    except (OSError, yaml.YAMLError, TypeError) as error:
        raise SuiteError(f"cannot read {SUITES_FILE}: {error}") from error
    except KeyError as error:
        raise SuiteError(f"no suite {name!r} in {SUITES_FILE}") from error
    try:
        gate = {str(metric): float(minimum) for metric, minimum in entry.get("gate", {}).items()}
        golden = SUITES_FILE.parent / entry["file"]
        corpus = str(entry["corpus"])
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise SuiteError(f"suite {name!r} in {SUITES_FILE} is malformed: {error!r}") from error
    unknown = sorted(set(gate) - GATED_METRICS)
    if unknown:
        raise SuiteError(f"unknown gate metric {unknown[0]!r} in suite {name!r}")
    return Suite(name, corpus, gate, _read_golden(golden))


def _read_golden(path: Path) -> list[Question]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise SuiteError(f"cannot read {path}: {error}") from error
    return [_parse_question(path, number, line) for number, line in enumerate(lines, start=1)]


def _parse_question(path: Path, number: int, line: str) -> Question:
    """Only the fields the run needs; the full schema check is the validator of T-019."""
    try:
        row: Any = json.loads(line)
        spans = [(float(start), float(end)) for start, end in row["gold_spans"]]
        return Question(row["type"], row["question"], row["video"], spans)
    except (KeyError, TypeError, ValueError) as error:
        raise SuiteError(f"{path}:{number}: malformed question: {error!r}") from error


def _run_variant(suite: Suite, service: Service, variant: str) -> VariantResult:
    pipeline = None if variant == SERVED else variant
    answers = [service.ask(suite.corpus, q.question, pipeline) for q in suite.questions]
    # Unanswerable questions count for latency but not for retrieval (docs/evaluation-plan.md, 4).
    hits = [
        [c.video_slug == q.video and is_hit(c.span, q.gold_spans) for c in answer.citations[:1]]
        for q, answer in zip(suite.questions, answers, strict=True)
        if q.type != "sin_respuesta"
    ]
    return VariantResult(
        variant=variant,
        questions=len(suite.questions),
        recall_at_1=recall_at_k(hits, 1),
        client_p50_ms=median(a.client_ms for a in answers),
        service_p50_ms=median(a.service_ms for a in answers),
    )


def _gate_failures(suite: Suite, results: list[VariantResult]) -> list[str]:
    failures = []
    for result in results:
        values = {"recall_at_1": result.recall_at_1}
        failures += [
            f"{result.variant}: {metric} {values[metric]:.3f} < {minimum}"
            for metric, minimum in suite.gate.items()
            if values[metric] < minimum
        ]
    return failures


def _run(args: argparse.Namespace, argv: Sequence[str]) -> int:
    suite = load_suite(args.suite)
    service = Service(args.target)
    try:
        results = [_run_variant(suite, service, variant) for variant in args.pipeline]
    finally:
        service.close()
    for result in results:
        sys.stdout.write(summary_line(suite.name, result) + "\n")
    if args.report is not None:
        command = f"uv run clipcite-eval {shlex.join(argv)}"
        day = datetime.now(UTC).date().isoformat()
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(markdown_report(suite.name, command, day, results), encoding="utf-8")
    if not args.gate:
        return 0
    failures = _gate_failures(suite, results)
    for failure in failures:
        sys.stderr.write(f"clipcite-eval: gate failed: {failure}\n")
    if failures:
        return 1
    sys.stdout.write(f"{suite.name}: gate passed\n")
    return 0


def _check_file(path: Path, bundles: Path | None) -> tuple[list[GoldenItem], list[str]]:
    """Schema and cross-line problems of a golden set; the lock is checked by the caller."""
    items, problems = parse_golden(path)
    corpora = sorted({item.corpus for item in items})
    if bundles is not None and len(corpora) > 1:
        problems.append(f"--bundles holds the videos of one corpus, and the file has {corpora}")
    durations: dict[tuple[str, str], float] = {}
    for corpus in corpora:
        videos = {item.video for item in items if item.corpus == corpus}
        source = bundles if bundles is not None else Path("corpora") / corpus / "manifest.yaml"
        try:
            if bundles is not None:
                durations |= bundle_durations(bundles, corpus, videos)
            else:
                durations |= manifest_durations(source, corpus)
        except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as error:
            hint = "" if bundles is not None else "; pass --bundles for a corpus without a manifest"
            problems.append(
                f"corpus {corpus}: cannot read the durations of {source} ({error!r}){hint}"
            )
    return items, problems + check_items(items, durations)


def _validate(args: argparse.Namespace) -> int:
    items, problems = _check_file(args.file, args.bundles)
    lock = args.file.parent / LOCK_NAME
    if lock.exists():
        try:
            check_splits(items, lock)
        except GoldenError as error:
            problems += error.problems
    if args.min_count is not None and len(items) < args.min_count:
        problems.append(f"{len(items)} valid questions, fewer than {args.min_count}")
    return _report_problems(args.file, problems, f"{len(items)} valid questions")


def _freeze(args: argparse.Namespace) -> int:
    items, problems = _check_file(args.file, args.bundles)
    lock = args.file.parent / LOCK_NAME
    if not problems:
        try:
            freeze_splits(items, lock)
        except GoldenError as error:
            problems = error.problems
    return _report_problems(args.file, problems, f"splits of {len(items)} questions in {lock}")


def _report_problems(path: Path, problems: list[str], success: str) -> int:
    for problem in problems:
        sys.stderr.write(f"clipcite-eval: {path}: {problem}\n")
    if problems:
        return 1
    sys.stdout.write(f"{path}: {success}\n")
    return 0


def _target(value: str) -> str:
    url = urlsplit(value)
    if url.scheme not in {"http", "https"} or not url.netloc:
        raise argparse.ArgumentTypeError("target must be an http or https URL")
    return value


def _variants(value: str) -> list[str]:
    names = value.split(",")
    if "" in names:
        raise argparse.ArgumentTypeError("pipeline must be a comma-separated list of names")
    return names


def main(argv: Sequence[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="clipcite-eval")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="ask a suite's questions to the service and score them")
    run.add_argument("--suite", required=True, help="suite name in evals/suites.yaml")
    run.add_argument("--target", required=True, type=_target, help="base URL of the service")
    run.add_argument(
        "--pipeline",
        type=_variants,
        default=[SERVED],
        help=f"comma-separated variants, one run each (default: {SERVED})",
    )
    run.add_argument("--report", type=Path, help="write a Markdown table, one row per variant")
    run.add_argument("--gate", action="store_true", help="exit 1 if a variant misses the gate")
    validate = commands.add_parser("validate", help="check a golden set and its frozen splits")
    validate.add_argument("--min-count", type=int, help="fail with fewer valid questions")
    freeze = commands.add_parser(
        "freeze-splits", help=f"write the split of each class to {LOCK_NAME}"
    )
    for command in (validate, freeze):
        command.add_argument("file", type=Path, help="golden set, one JSON question per line")
        command.add_argument(
            "--bundles",
            type=Path,
            help="read durations from <dir>/<video>/video.json, not corpora/<corpus>/manifest.yaml",
        )
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _validate(args)
        if args.command == "freeze-splits":
            return _freeze(args)
        return _run(args, argv)
    except (SuiteError, ServiceError, ValueError, OSError) as error:
        sys.stderr.write(f"clipcite-eval: {error}\n")
        return 2

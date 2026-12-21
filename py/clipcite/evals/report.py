"""Results of a suite run: one line per variant on the console, one table row in Markdown."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from clipcite.evals.bootstrap import RESAMPLES, SEED, paired_bootstrap_ci
from clipcite.evals.local import TOP_K, LocalResult
from clipcite.evals.metrics import HIT_MIN_TIOU

LOCAL_BEGIN = "<!-- clipcite-eval run-local: begin -->"
LOCAL_END = "<!-- clipcite-eval run-local: end -->"

TABLE_HEADER = (
    f"| Variante | Preguntas | Recall@1 (tIoU ≥ {str(HIT_MIN_TIOU).replace('.', ',')}) "
    "| p50 cliente (ms) | p50 servicio (ms) |"
)


@dataclass(frozen=True)
class VariantResult:
    variant: str
    questions: int
    recall_at_1: float
    client_p50_ms: float
    service_p50_ms: float


def summary_line(suite: str, result: VariantResult) -> str:
    return (
        f"{suite} / {result.variant} / {result.questions} questions: "
        f"recall@1 (tIoU >= {HIT_MIN_TIOU}) {result.recall_at_1:.3f}, "
        f"p50 client {result.client_p50_ms:.1f} ms, "
        f"p50 service {result.service_p50_ms:.1f} ms"
    )


def markdown_report(suite: str, command: str, day: str, results: list[VariantResult]) -> str:
    """Spanish Markdown, as every document under docs/, with the command that made it."""
    rows = [
        f"| {r.variant} | {r.questions} | {_decimal(r.recall_at_1, 3)} | "
        f"{_decimal(r.client_p50_ms, 1)} | {_decimal(r.service_p50_ms, 1)} |"
        for r in results
    ]
    return "\n".join(
        [
            f"# Suite `{suite}`",
            "",
            f"Generado el {day} (UTC) con:",
            "",
            "```",
            command,
            "```",
            "",
            "Latencia p50 de extremo a extremo medida por el cliente del harness; la del servicio "
            "es su `usage.ms`.",
            "",
            TABLE_HEADER,
            "|---|---|---|---|---|",
            *rows,
            "",
        ]
    )


def local_summary_line(suite: str, result: LocalResult) -> str:
    return (
        f"{suite} / {result.variant} / {len(result.hits)} answerable: "
        f"recall@1 {result.recall(1):.3f}, recall@5 {result.recall(5):.3f}, "
        f"recall@10 {result.recall(10):.3f}, mrr {result.mrr:.3f}"
    )


def local_section(suite: str, command: str, day: str, results: Sequence[LocalResult]) -> str:
    """The section of a report that `run-local` owns, between its two markers. Each variant
    after the first is compared with the first on Recall@5, question by question."""
    rows = []
    for r in results:
        low, high = r.recall_at_5_ci()
        rows.append(
            f"| {r.variant} | {len(r.hits)} | {_decimal(r.recall(1), 3)} | "
            f"{_decimal(r.recall(5), 3)} ({_decimal(low, 3)} a {_decimal(high, 3)}) | "
            f"{_decimal(r.recall(10), 3)} | {_decimal(r.mrr, 3)} |"
        )
    base = results[0]
    differences = []
    for r in results[1:]:
        mean, low, high = paired_bootstrap_ci(r.recall_at_5_each, base.recall_at_5_each)
        differences.append(
            f"Recall@5 de `{r.variant}` − `{base.variant}`: {_signed(mean)} "
            f"(IC 95 %: {_signed(low)} a {_signed(high)})."
        )
    tiou = str(HIT_MIN_TIOU).replace(".", ",")
    resamples = f"{RESAMPLES:,}".replace(",", ".")
    return "\n".join(
        [
            LOCAL_BEGIN,
            f"Suite `{suite}`, generado el {day} (UTC) con:",
            "",
            "```",
            command,
            "```",
            "",
            f"Pata léxica de `search_moments` sobre el índice local, {TOP_K} resultados por "
            f"pregunta; un acierto solapa un tramo correcto con tIoU ≥ {tiou}, y las preguntas "
            "`sin_respuesta` no cuentan. Entre paréntesis, el intervalo del 95 % por remuestreo "
            f"({resamples} remuestras, semilla {SEED}).",
            "",
            "| Variante | Preguntas con respuesta | Recall@1 | Recall@5 | Recall@10 | MRR |",
            "|---|---|---|---|---|---|",
            *rows,
            "",
            *differences,
            LOCAL_END,
        ]
    )


def local_section_bounds(path: Path) -> tuple[int, int] | None:
    """Where the run-local section starts and ends in an existing report, or None for a report
    still to be written. A report without exactly one pair of markers, in order, is refused."""
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    begin = text.find(LOCAL_BEGIN)
    end = text.find(LOCAL_END, begin + 1)
    if begin < 0 or end < 0 or text.count(LOCAL_BEGIN) != 1 or text.count(LOCAL_END) != 1:
        raise ValueError(f"{path} needs one {LOCAL_BEGIN} followed by one {LOCAL_END}")
    return begin, end + len(LOCAL_END)


def replace_local_section(path: Path, section: str) -> None:
    """Write the section to a new report, or in place of the old one in an existing report,
    keeping what is written around it."""
    bounds = local_section_bounds(path)
    if bounds is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(section + "\n", encoding="utf-8")
        return
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: bounds[0]] + section + text[bounds[1] :], encoding="utf-8")


def _signed(value: float) -> str:
    return ("+" if value >= 0 else "−") + _decimal(abs(value), 3)


def _decimal(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")

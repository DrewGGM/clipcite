"""Results of a suite run: one line per variant on the console, one table row in Markdown."""

from dataclasses import dataclass

from clipcite.evals.metrics import HIT_MIN_TIOU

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


def _decimal(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")

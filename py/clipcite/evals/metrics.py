"""Retrieval metrics. Pure functions, no I/O."""

from collections.abc import Sequence

type Span = tuple[float, float]

# A retrieved moment hits when it overlaps a gold span this much (docs/evaluation-plan.md, 4).
HIT_MIN_TIOU = 0.3


def tiou(a: Span, b: Span) -> float:
    """Temporal intersection over union of two spans, in seconds."""
    for start, end in (a, b):
        if end <= start:
            raise ValueError(f"span ({start}, {end}) must have positive length")
    intersection = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    union = (a[1] - a[0]) + (b[1] - b[0]) - intersection
    return intersection / union


def is_hit(retrieved: Span, gold_spans: Sequence[Span]) -> bool:
    return any(tiou(retrieved, gold) >= HIT_MIN_TIOU for gold in gold_spans)


def recall_at_k(hits: Sequence[Sequence[bool]], k: int) -> float:
    """Share of questions with a hit among their first k results; `hits` is ranked per question."""
    if not hits:
        raise ValueError("recall needs at least one question")
    return sum(any(ranked[:k]) for ranked in hits) / len(hits)

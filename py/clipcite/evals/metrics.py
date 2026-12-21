"""Retrieval and citation metrics (docs/evaluation-plan.md, section 4). Pure functions, no I/O.

A ranked list of hits is one `bool` per retrieved moment, best first: `True` when the moment
hits a gold span of the question (`is_hit`).
"""

import math
from collections.abc import Sequence

type Span = tuple[float, float]

# A retrieved moment hits when it overlaps a gold span this much (docs/evaluation-plan.md, 4).
HIT_MIN_TIOU = 0.3
# A citation may start this many seconds before its gold span (docs/evaluation-plan.md, 4).
CITATION_LEAD_S = 10.0
# Both limits are inclusive, compared at this many decimals: a value that misses one only by
# float rounding (tIoU 0.29999999999999993, a citation 10.000000000000002 s early) still counts.
LIMIT_DECIMALS = 9


def tiou(a: Span, b: Span) -> float:
    """Temporal intersection over union of two spans, in seconds."""
    for start, end in (a, b):
        if end <= start:
            raise ValueError(f"span ({start}, {end}) must have positive length")
    intersection = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    union = (a[1] - a[0]) + (b[1] - b[0]) - intersection
    return intersection / union


def is_hit(span: Span, gold_spans: Sequence[Span], threshold: float = HIT_MIN_TIOU) -> bool:
    return any(_at_least(tiou(span, gold), threshold) for gold in gold_spans)


def citation_time_correct(
    cite_start_s: float, gold_spans: Sequence[Span], lead_s: float = CITATION_LEAD_S
) -> bool:
    """The citation starts inside a gold span or at most `lead_s` seconds before it."""
    return any(
        _at_least(cite_start_s, start - lead_s) and _at_least(end, cite_start_s)
        for start, end in gold_spans
    )


def recall_at_k(hits: Sequence[Sequence[bool]], k: int) -> float:
    """Share of questions with a hit among their first k results."""
    _check_questions(hits)
    _check_k(k)
    return sum(any(ranked[:k]) for ranked in hits) / len(hits)


def mrr(hits: Sequence[Sequence[bool]]) -> float:
    """Mean over questions of 1 / rank of the first hit, 0 for a question without one."""
    _check_questions(hits)
    return sum(_reciprocal_rank(ranked) for ranked in hits) / len(hits)


def ndcg_at_k(hits: Sequence[Sequence[bool]], k: int = 10) -> float:
    """Mean binary nDCG over the first k results.

    The ideal ranking puts every hit of the whole list first, so a hit below k lowers the score.
    """
    _check_questions(hits)
    _check_k(k)
    return sum(_ndcg(ranked, k) for ranked in hits) / len(hits)


def slide_hit_at_k(
    pred_slides: Sequence[Sequence[int | None]], gold_slides: Sequence[int | None], k: int
) -> float:
    """Share of questions whose gold slide is among the slides of their first k moments.

    Questions without a gold slide are left out. A moment of another video than the
    question's must come as `None`: slide indexes only mean something within one video.
    """
    _check_k(k)
    # zip(strict=True) raises ValueError unless there is one list of predictions per question.
    scored = [
        gold in predicted[:k]
        for predicted, gold in zip(pred_slides, gold_slides, strict=True)
        if gold is not None
    ]
    if not scored:
        raise ValueError("slide hit needs at least one question with a gold slide")
    return sum(scored) / len(scored)


def _at_least(value: float, limit: float) -> bool:
    return round(value - limit, LIMIT_DECIMALS) >= 0


def _reciprocal_rank(ranked: Sequence[bool]) -> float:
    for rank, hit in enumerate(ranked, start=1):
        if hit:
            return 1 / rank
    return 0.0


def _ndcg(ranked: Sequence[bool], k: int) -> float:
    ideal = _dcg(sorted(ranked, reverse=True)[:k])
    return _dcg(ranked[:k]) / ideal if ideal else 0.0


def _dcg(ranked: Sequence[bool]) -> float:
    return sum(hit / math.log2(rank + 1) for rank, hit in enumerate(ranked, start=1))


def _check_questions(hits: Sequence[Sequence[bool]]) -> None:
    if not hits:
        raise ValueError("the metric needs at least one question")


def _check_k(k: int) -> None:
    if k < 1:
        raise ValueError(f"k must be at least 1, not {k}")

"""Alignment metrics of experiment E1 (docs/evaluation-plan.md, sections 4 and 6). No I/O.

A slide boundary is the instant the screen changes to another slide. A predicted boundary
matches at most one labelled boundary at most `tol_s` away, and the count of matches is the
largest such pairing. A labelled word time is the instant the word starts; each labelled word
pairs with its own transcript word of the same text.
"""

import math
import statistics
from collections.abc import Sequence

from clipcite.align.moments import SpokenWord

BOUNDARY_TOL_S = 2.0
_LIMIT_DECIMALS = 9
_PUNCTUATION = ".,;:¿?¡!\"'«»“”()[]…-—"


def _boundary_matches(pred: Sequence[float], gold: Sequence[float], tol_s: float) -> int:
    """Size of the largest one-to-one pairing of predicted and labelled boundaries within
    `tol_s`. On sorted lists, pairing the earliest two that fit and skipping the earlier of two
    that do not is optimal: the earlier one cannot fit anything later."""
    if tol_s < 0:
        raise ValueError(f"the tolerance must not be negative, not {tol_s}")
    ps, gs = sorted(pred), sorted(gold)
    i = j = matches = 0
    while i < len(ps) and j < len(gs):
        # Rounded, so that a gap of exactly the tolerance counts despite binary fractions.
        if round(abs(ps[i] - gs[j]) - tol_s, _LIMIT_DECIMALS) <= 0:
            matches += 1
            i += 1
            j += 1
        elif ps[i] < gs[j]:
            i += 1
        else:
            j += 1
    return matches


def boundary_f1(
    pred: Sequence[float], gold: Sequence[float], tol_s: float = BOUNDARY_TOL_S
) -> tuple[float, float, float]:
    """Precision, recall and F1. With nothing predicted precision is 1, with nothing labelled
    recall is 1, so an empty side scores F1 0 against a non-empty one and 1 against another."""
    matches = _boundary_matches(pred, gold, tol_s)
    return _scores(matches, len(pred), len(gold))


def pooled_boundary_f1(
    videos: Sequence[tuple[Sequence[float], Sequence[float]]], tol_s: float = BOUNDARY_TOL_S
) -> tuple[float, float, float]:
    """Precision, recall and F1 over the matches of every video at once, as (pred, gold) pairs."""
    matches = sum(_boundary_matches(pred, gold, tol_s) for pred, gold in videos)
    return _scores(
        matches, sum(len(pred) for pred, _ in videos), sum(len(gold) for _, gold in videos)
    )


def word_time_drift(
    pred: Sequence[SpokenWord], gold: Sequence[tuple[str, float]]
) -> tuple[float, float]:
    """Median and inclusive 95th percentile of the absolute start-time error, in seconds.

    Words are compared by text, case and punctuation ignored. The labels of one text pair one to
    one with transcript words of that text, in the pairing of least total error, so two labels
    never share a transcript word.
    """
    if not gold:
        raise ValueError("no gold words to measure")
    starts: dict[str, list[float]] = {}
    for word in pred:
        starts.setdefault(_normalized(word.w), []).append(word.s)
    labels: dict[str, list[float]] = {}
    for text, t in gold:
        labels.setdefault(_normalized(text), []).append(t)
    errors = []
    for text, times in labels.items():
        candidates = sorted(starts.get(text, []))
        if len(candidates) < len(times):
            raise ValueError(f"the transcript has fewer words {text!r} than the labels")
        errors += _paired_errors(sorted(times), candidates)
    if len(errors) == 1:
        return errors[0], errors[0]
    p95 = statistics.quantiles(errors, n=20, method="inclusive")[-1]
    return statistics.median(errors), p95


def _paired_errors(labels: Sequence[float], starts: Sequence[float]) -> list[float]:
    """Errors of the least-total-error pairing of sorted labels with as many of the sorted
    starts: an optimal pairing of sorted points on a line keeps their order, so a table over
    (labels paired, starts seen) finds it."""
    n, m = len(labels), len(starts)
    cost = [[0.0] * (m + 1)] + [[math.inf] * (m + 1) for _ in range(n)]
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            paired = cost[i - 1][j - 1] + abs(labels[i - 1] - starts[j - 1])
            cost[i][j] = min(cost[i][j - 1], paired)
    errors, i, j = [], n, m
    while i > 0:
        if cost[i][j] == cost[i][j - 1] and j > i:
            j -= 1
            continue
        errors.append(abs(labels[i - 1] - starts[j - 1]))
        i, j = i - 1, j - 1
    return errors


def _scores(matches: int, predicted: int, labelled: int) -> tuple[float, float, float]:
    precision = matches / predicted if predicted else 1.0
    recall = matches / labelled if labelled else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def _normalized(text: str) -> str:
    return text.strip().strip(_PUNCTUATION).lower()

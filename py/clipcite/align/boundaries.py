"""Slide changes from the distances between consecutive frames. No I/O.

The rule departs from the wording of ADR-0001, which needs more than consecutive distances; the
deviation and what it costs are in docs/open-questions.md (T-010).

`distances[i]` compares frame i with frame i + 1, sampled at `fps`. A distance above the threshold
is a spike: the screen changed between those two frames. Spikes closer together than
`min_hold_s` form a burst, because no slide stays on screen that briefly:

- a burst of exactly two spikes is a blink (a pop-up or a window shown and taken away, so the
  screen goes back to where it was) and makes no boundary;
- any other burst (one cut, or the steps of an animation) makes one boundary at the first frame
  after its last spike, if what follows stays on screen at least `min_hold_s`.

With consecutive distances alone, a two-frame cross-fade and a slide shown for less than
`min_hold_s` between two others both look like a blink, and the boundary to what follows is
missed; the boundary F1 of the alignment pilot (T-015) measures what that costs.
"""

from collections.abc import Sequence
from itertools import pairwise

# Defaults of the plan (T-010, ADR-0001); tuned per corpus in the alignment pilot (E1, T-015).
DEFAULT_THRESHOLD = 12
DEFAULT_MIN_HOLD_S = 2.0


def detect_boundaries(
    distances: Sequence[int],
    fps: float,
    threshold: int = DEFAULT_THRESHOLD,
    min_hold_s: float = DEFAULT_MIN_HOLD_S,
) -> list[float]:
    spikes = [i for i, distance in enumerate(distances) if distance > threshold]
    bursts: list[list[int]] = []
    for spike in spikes:
        if bursts and (spike - bursts[-1][-1]) / fps < min_hold_s:
            bursts[-1].append(spike)
        else:
            bursts.append([spike])
    boundaries: list[float] = []
    for burst in bursts:
        last = burst[-1]
        # Frames last + 1 .. len(distances) follow the burst until the video ends.
        holds = (len(distances) - last) / fps >= min_hold_s
        if len(burst) != 2 and holds:
            boundaries.append((last + 1) / fps)
    return boundaries


def intervals_from_boundaries(
    boundaries: Sequence[float], duration_s: float
) -> list[tuple[float, float]]:
    """Cover [0, duration_s] with consecutive intervals cut at the boundaries inside it."""
    cuts = sorted({b for b in boundaries if 0 < b < duration_s})
    edges = [0.0, *cuts, duration_s]
    return list(pairwise(edges))

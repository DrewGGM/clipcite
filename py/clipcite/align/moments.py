"""Moments: the unit of search, citation and labelling (ADR-0001). No I/O.

Words go to the slide whose interval holds their midpoint, taken as the running maximum over the
words so far so that the slide never goes back when the model nests one word inside another;
words before the first interval or after the last go to that slide. Inside a slide, a moment ends
at the end of the phrase nearest to `target_s` from its start, never later than `max_s`, or at the
last word that fits when no phrase ends in time; the end of a phrase is a word that closes a
transcript segment, ends in . ? ! or …, or is the last word on the slide. A moment spans from its
first word to the latest end among its words, cut short where the next moment starts or its slide
ends, so moments never overlap and silence makes no moment. A moment left with no duration (an
instant word, or one nested before the next) hands its words to the moment before it, or after it
when it is the first. A moment shorter than `min_s` merges into a neighbour when the result stays
within `max_s`, preferring the neighbour on the same slide; a merge across slides keeps the slide
that covers more of the merged moment.

These are the only moment rules in the repository (CONTRIBUTING.md, one place per decision).
"""

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

_SENTENCE_END = (".", "?", "!", "…")


class SpokenWord(Protocol):
    """What a moment needs of a transcript word (`clipcite.ingest.asr.Word` fits)."""

    @property
    def w(self) -> str: ...
    @property
    def s(self) -> float: ...
    @property
    def e(self) -> float: ...


class SpokenSegment(Protocol):
    @property
    def s(self) -> float: ...
    @property
    def e(self) -> float: ...


@dataclass(frozen=True)
class Moment:
    t_start_s: float
    t_end_s: float
    slide_idx: int | None
    text: str


@dataclass(frozen=True)
class _Draft:
    first: int
    last: int
    start: float
    end: float
    slide_idx: int | None


def build_moments(
    words: Sequence[SpokenWord],
    segments: Sequence[SpokenSegment],
    slide_intervals: Sequence[tuple[float, float]],
    max_s: float = 90.0,
    min_s: float = 15.0,
    target_s: float = 60.0,
) -> list[Moment]:
    phrase_end = _phrase_ends(words, segments)
    drafts: list[_Draft] = []
    for first, last, slide_idx in _slide_runs(words, slide_intervals):
        lo_bound, hi_bound = (
            (-float("inf"), float("inf")) if slide_idx is None else slide_intervals[slide_idx]
        )
        for lo, hi in _cuts(words, phrase_end, first, last, max_s, target_s):
            start = max(words[lo].s, lo_bound)
            end = min(max(w.e for w in words[lo : hi + 1]), hi_bound, start + max_s)
            drafts.append(_Draft(lo, hi, start, end, slide_idx))
    drafts = _absorb_empty(_no_overlap(drafts))
    drafts = _merge_short(drafts, slide_intervals, max_s, min_s)
    return [_moment(words, d) for d in drafts]


def fixed_windows(words: Sequence[SpokenWord], window_s: float = 60.0) -> list[Moment]:
    """The B0 baseline: words grouped by the fixed window their start falls in, no slides."""
    drafts: list[_Draft] = []
    for n, word in enumerate(words):
        window = int(word.s // window_s)
        if drafts and int(words[drafts[-1].first].s // window_s) == window:
            last = drafts[-1]
            drafts[-1] = replace(last, last=n, end=max(last.end, word.e))
        else:
            drafts.append(_Draft(n, n, word.s, word.e, None))
    return [_moment(words, d) for d in _absorb_empty(_no_overlap(drafts))]


def _phrase_ends(words: Sequence[SpokenWord], segments: Sequence[SpokenSegment]) -> list[bool]:
    ends = [word.w.endswith(_SENTENCE_END) for word in words]
    starts = [word.s for word in words]
    for segment in segments:
        # The last word that starts inside the segment closes it.
        n = bisect_left(starts, segment.e) - 1
        if n >= 0 and starts[n] >= segment.s:
            ends[n] = True
    return ends


def _slide_of(midpoint: float, slide_intervals: Sequence[tuple[float, float]]) -> int:
    for idx, (_, end) in enumerate(slide_intervals):
        if midpoint < end:
            return idx
    return len(slide_intervals) - 1


def _slide_runs(
    words: Sequence[SpokenWord], slide_intervals: Sequence[tuple[float, float]]
) -> list[tuple[int, int, int | None]]:
    """Maximal runs of consecutive words on the same slide: (first, last, slide)."""
    runs: list[tuple[int, int, int | None]] = []
    midpoint = -float("inf")
    for n, word in enumerate(words):
        midpoint = max(midpoint, (word.s + word.e) / 2)
        slide_idx = _slide_of(midpoint, slide_intervals) if slide_intervals else None
        if runs and runs[-1][2] == slide_idx:
            runs[-1] = (runs[-1][0], n, slide_idx)
        else:
            runs.append((n, n, slide_idx))
    return runs


def _cuts(
    words: Sequence[SpokenWord],
    phrase_end: Sequence[bool],
    first: int,
    last: int,
    max_s: float,
    target_s: float,
) -> list[tuple[int, int]]:
    cuts: list[tuple[int, int]] = []
    lo = first
    while lo <= last:
        t0 = words[lo].s
        # A word longer than max_s still makes a moment, cut to max_s by the caller.
        fits = [n for n in range(lo, last + 1) if words[n].e - t0 <= max_s] or [lo]
        ends = [n for n in fits if phrase_end[n] or n == last] or [fits[-1]]
        hi = min(ends, key=lambda n: (abs(words[n].e - t0 - target_s), n))
        cuts.append((lo, hi))
        lo = hi + 1
    return cuts


def _no_overlap(drafts: list[_Draft]) -> list[_Draft]:
    """Words may overlap in time; a moment ends where the next one starts."""
    return [
        replace(draft, end=min(draft.end, after.start))
        for draft, after in zip(drafts, drafts[1:], strict=False)
    ] + drafts[-1:]


def _absorb_empty(drafts: list[_Draft]) -> list[_Draft]:
    out: list[_Draft] = []
    pending_first: int | None = None
    for draft in drafts:
        if draft.end > draft.start:
            if pending_first is not None:
                draft = replace(draft, first=pending_first)
                pending_first = None
            out.append(draft)
        elif out:
            out[-1] = replace(out[-1], last=draft.last)
        elif pending_first is None:
            pending_first = draft.first
    if pending_first is not None:
        # No draft kept a duration (every word instant or clipped away): one moment keeps them.
        last = drafts[-1]
        return [replace(last, first=pending_first, end=max(last.end, last.start))]
    return out


def _merge_short(
    drafts: list[_Draft],
    slide_intervals: Sequence[tuple[float, float]],
    max_s: float,
    min_s: float,
) -> list[_Draft]:
    out = list(drafts)
    n = 0
    while n < len(out):
        if out[n].end - out[n].start >= min_s:
            n += 1
            continue
        partner = _merge_partner(out, n, max_s)
        if partner is None:
            n += 1
            continue
        a, b = sorted((n, partner))
        out[a : b + 1] = [_merged(out[a], out[b], slide_intervals)]
        n = a
    return out


def _merge_partner(drafts: list[_Draft], n: int, max_s: float) -> int | None:
    candidates = [k for k in (n - 1, n + 1) if 0 <= k < len(drafts)]
    fitting = [
        k
        for k in candidates
        if max(drafts[k].end, drafts[n].end) - min(drafts[k].start, drafts[n].start) <= max_s
    ]
    same_slide = [k for k in fitting if drafts[k].slide_idx == drafts[n].slide_idx]
    pool = same_slide or fitting
    if not pool:
        return None
    return min(pool, key=lambda k: (drafts[k].end - drafts[k].start, k))


def _merged(a: _Draft, b: _Draft, slide_intervals: Sequence[tuple[float, float]]) -> _Draft:
    slide_idx = a.slide_idx
    if a.slide_idx != b.slide_idx:
        # Different slides only happen with intervals, so there is a slide to choose.
        coverage = [min(b.end, end) - max(a.start, start) for start, end in slide_intervals]
        slide_idx = max(range(len(coverage)), key=lambda k: (coverage[k], -k))
    return _Draft(a.first, b.last, a.start, b.end, slide_idx)


def _moment(words: Sequence[SpokenWord], draft: _Draft) -> Moment:
    text = " ".join(word.w for word in words[draft.first : draft.last + 1])
    return Moment(draft.start, draft.end, draft.slide_idx, text)

"""What `clipcite-eval` reads from this machine: the local index and the bundles under data/.

`run-local` scores the two lexical variants of experiment E1 straight against the local
PostgreSQL, both through `search_moments` with only its lexical leg (ADR-0002). `lexical-moments`
searches the corpus as indexed. `lexical-fixed60`, baseline B0 (ADR-0001, alternative 1),
searches the shadow corpus `<corpus>-fixed60`, which every run rebuilds from the transcripts of
the corpus's videos: fixed 60 s windows, no slides, and the video title as context header.
The shadow takes the visibility of the corpus row, never that of a bundle on disk, and a bundle
whose video is not the one in the index is refused, so both variants search the same videos.
"""

import json
import math
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import psycopg

from clipcite.align.moments import fixed_windows
from clipcite.evals.bootstrap import paired_bootstrap_ci
from clipcite.evals.golden import SPLITS
from clipcite.evals.metrics import is_hit, mrr, recall_at_k
from clipcite.index.bundle import SLUG, Bundle, BundleMoment, read_bundle
from clipcite.index.load import load_bundle
from clipcite.ingest.asr import Word

FIXED60 = "lexical-fixed60"
MOMENTS = "lexical-moments"
VARIANTS = (FIXED60, MOMENTS)
SHADOW_SUFFIX = "-fixed60"
TOP_K = 10

_SEARCH = """
SELECT v.slug, m.t_start_s::float8, m.t_end_s::float8
FROM search_moments(%s, %s, NULL, %s, true, false, false) AS s
JOIN moment m ON m.id = s.moment_id
JOIN video v ON v.id = m.video_id
ORDER BY s.rrf_score DESC, s.moment_id
"""
_VIDEOS = """
SELECT v.slug, v.content_sha256, c.visibility FROM video v JOIN corpus c ON c.id = v.corpus_id
WHERE c.slug = %s ORDER BY v.slug
"""
# The title marks a corpus as a shadow this module may rewrite; any other corpus is refused.
SHADOW_TITLE = "B0: fixed 60 s windows, rebuilt by clipcite-eval run-local"
_SHADOW = """
SELECT title, (SELECT count(*) FROM slide s JOIN video v ON v.id = s.video_id
               WHERE v.corpus_id = c.id)
FROM corpus c WHERE c.slug = %s
"""
_STALE = """
SELECT v.id FROM video v JOIN corpus c ON c.id = v.corpus_id
WHERE c.slug = %s AND NOT v.content_sha256 = ANY(%s)
"""


class LocalDataError(Exception):
    """A label file, a bundle or the local index cannot give what the command needs."""


@dataclass(frozen=True)
class LocalQuestion:
    question: str
    video: str
    gold_spans: list[tuple[float, float]]


@dataclass(frozen=True)
class LocalResult:
    variant: str
    hits: list[list[bool]]

    @property
    def recall_at_5_each(self) -> list[float]:
        return [float(any(ranked[:5])) for ranked in self.hits]

    def recall(self, k: int) -> float:
        return recall_at_k(self.hits, k)

    @property
    def mrr(self) -> float:
        return mrr(self.hits)

    def recall_at_5_ci(self) -> tuple[float, float]:
        each = self.recall_at_5_each
        _, low, high = paired_bootstrap_ci(each, [0.0] * len(each))
        return low, high


def local_dsn() -> str:
    dsn = os.environ.get("CLIPCITE_DSN")
    if not dsn:
        raise LocalDataError("CLIPCITE_DSN is not set; export it from .env")
    return dsn


def run_local(
    dsn: str, corpus: str, questions: list[LocalQuestion], variants: list[str], data: Path
) -> list[LocalResult]:
    if not questions:
        raise LocalDataError("the suite has no answerable question")
    if FIXED60 in variants:
        rebuild_fixed60(dsn, corpus, data)
    results = []
    with psycopg.connect(dsn) as conn:
        for variant in variants:
            searched = corpus + SHADOW_SUFFIX if variant == FIXED60 else corpus
            hits = [_hits(conn, searched, question) for question in questions]
            results.append(LocalResult(variant, hits))
    return results


def rebuild_fixed60(dsn: str, corpus: str, data: Path) -> None:
    """Load the fixed windows of every video of `corpus` into its shadow corpus and drop the
    shadow videos the corpus no longer has, in one transaction."""
    shadow = corpus + SHADOW_SUFFIX
    with psycopg.connect(dsn, autocommit=True) as conn, conn.transaction():
        videos = conn.execute(_VIDEOS, (corpus,)).fetchall()
        if not videos:
            raise LocalDataError(f"corpus {corpus} has no video in the local index")
        existing = conn.execute(_SHADOW, (shadow,)).fetchall()
        if existing and existing[0] != (SHADOW_TITLE, 0):
            raise LocalDataError(f"corpus {shadow} exists and is not a shadow of {corpus}")
        for slug, sha256, visibility in videos:
            load_bundle(conn, _fixed60_bundle(data / corpus / slug, shadow, sha256, visibility))
        conn.execute("UPDATE corpus SET title = %s WHERE slug = %s", (SHADOW_TITLE, shadow))
        hashes = [sha256 for _, sha256, _ in videos]
        stale = [video_id for (video_id,) in conn.execute(_STALE, (shadow, hashes)).fetchall()]
        # The shadow corpus has moments only: no slide refers to its videos.
        conn.execute("DELETE FROM moment WHERE video_id = ANY(%s)", (stale,))
        conn.execute("DELETE FROM video WHERE id = ANY(%s)", (stale,))


def predicted_boundaries(bundle_dir: Path) -> list[float]:
    """Start of every slide interval of a bundle but the first, which starts the video."""
    slides = _read(bundle_dir / "slides.json")
    try:
        starts = sorted(float(start) for slide in slides for start, _ in slide["intervals"])
    except (KeyError, TypeError, ValueError) as error:
        raise LocalDataError(f"{bundle_dir / 'slides.json'}: malformed intervals") from error
    return starts[1:]


def transcript_words(bundle_dir: Path) -> list[Word]:
    transcript = _read(bundle_dir / "transcript.json")
    try:
        words = [Word(**word) for word in transcript["words"]]
    except (KeyError, TypeError) as error:
        raise LocalDataError(f"{bundle_dir / 'transcript.json'}: malformed words") from error
    if not all(isinstance(w.w, str) and _is_time(w.s) and _is_time(w.e) for w in words):
        raise LocalDataError(f"{bundle_dir / 'transcript.json'}: malformed words")
    return words


@dataclass(frozen=True)
class BoundaryLabels:
    corpus: str
    video: str
    # `dev` for the lecture that tunes the detector, `test` for those that measure it.
    split: str
    boundaries_s: list[float]


def read_boundary_labels(path: Path) -> BoundaryLabels:
    """A boundary label file, `<video>.json`, named after the video it labels."""
    label = _read(path)
    corpus, video = _label_video(path, label)
    if path.name != f"{video}.json":
        raise LocalDataError(f"{path}: a boundary label file is named <video>.json")
    split, times = label.get("split"), label.get("boundaries_s")
    if split not in SPLITS:
        raise LocalDataError(f"{path}: split must be one of {', '.join(SPLITS)}")
    if not isinstance(times, list) or not all(_is_time(t) for t in times):
        raise LocalDataError(f"{path}: boundaries_s must be a list of seconds")
    return BoundaryLabels(corpus, video, split, [float(t) for t in times])


def read_word_times(path: Path) -> tuple[str, str, list[tuple[str, float]]]:
    """Corpus, video and labelled (word, start) pairs of a word-time label file."""
    label = _read(path)
    corpus, video = _label_video(path, label)
    words = label.get("words")
    if not isinstance(words, list) or not all(
        isinstance(w, dict) and isinstance(w.get("w"), str) and _is_time(w.get("t")) for w in words
    ):
        raise LocalDataError(f"{path}: words must be a list of {{'w': text, 't': seconds}}")
    return corpus, video, [(w["w"], float(w["t"])) for w in words]


def _fixed60_bundle(bundle_dir: Path, shadow: str, sha256: str, visibility: str) -> Bundle:
    bundle = read_bundle(bundle_dir)
    if bundle.video.content_sha256 != sha256:
        raise LocalDataError(f"{bundle_dir} holds another video than the index; load it again")
    windows = fixed_windows(transcript_words(bundle_dir))
    moments = tuple(
        BundleMoment(w.t_start_s, w.t_end_s, None, w.text, bundle.video.title) for w in windows
    )
    return Bundle(replace(bundle.video, corpus=shadow, visibility=visibility), (), moments)


def _hits(conn: psycopg.Connection, corpus: str, question: LocalQuestion) -> list[bool]:
    rows = conn.execute(_SEARCH, (corpus, question.question, TOP_K)).fetchall()
    return [
        slug == question.video and is_hit((start, end), question.gold_spans)
        for slug, start, end in rows
    ]


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LocalDataError(f"cannot read {path}: {error}") from error


def _label_video(path: Path, label: Any) -> tuple[str, str]:
    if not isinstance(label, dict):
        raise LocalDataError(f"{path}: a label file is a JSON object")
    corpus, video = label.get("corpus"), label.get("video")
    # Both name a directory under data/.
    if not all(isinstance(slug, str) and SLUG.fullmatch(slug) for slug in (corpus, video)):
        raise LocalDataError(f"{path}: corpus and video must match {SLUG.pattern}")
    return str(corpus), str(video)


def _is_time(value: object) -> bool:
    # bool is a subclass of int, and json accepts NaN and Infinity.
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )

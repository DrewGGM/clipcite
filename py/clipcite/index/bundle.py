"""The video bundle: the only contract between the indexing pipeline and the index.

A bundle is a directory with video.json, slides.json, moments.json and keyframes/. Times are
seconds from the start of the video. `read_bundle` checks the whole bundle against this schema
before anything reaches the database. Error messages name files, fields and times, never the
text of a slide or a moment, because that text may come from a private recording.
"""

import json
import math
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

VIDEO_KEYS = frozenset(
    {
        "slug",
        "corpus",
        "visibility",
        "title",
        "source_url",
        "license",
        "attribution",
        "duration_s",
        "content_sha256",
    }
)
SLIDE_KEYS = frozenset({"idx", "keyframe", "ocr_text", "intervals"})
MOMENT_KEYS = frozenset({"t_start_s", "t_end_s", "slide_idx", "text", "context_header"})
VISIBILITIES = ("public", "private")
# Slugs become segments of thumbnail keys, so they cannot carry separators or dot segments.
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SHA256 = re.compile(r"[0-9a-f]{64}")
# Raster formats only: an SVG thumbnail could carry script.
_KEYFRAME = re.compile(r"keyframes/[A-Za-z0-9_-]+\.(?:png|jpg|jpeg|webp)")


class BundleError(ValueError):
    """The bundle breaks the format; the message starts with the file and field at fault."""


@dataclass(frozen=True)
class VideoMeta:
    slug: str
    corpus: str
    # Every corpus declares its visibility (ADR-0004); the loader refuses to change it.
    visibility: str
    title: str
    source_url: str | None
    license: str | None
    attribution: str | None
    duration_s: float
    content_sha256: str


@dataclass(frozen=True)
class BundleSlide:
    idx: int
    keyframe: str
    ocr_text: str
    intervals: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class BundleMoment:
    t_start_s: float
    t_end_s: float
    slide_idx: int | None
    text: str
    context_header: str


@dataclass(frozen=True)
class Bundle:
    video: VideoMeta
    slides: tuple[BundleSlide, ...]
    moments: tuple[BundleMoment, ...]


def read_bundle(path: Path) -> Bundle:
    video = _video(_json(path, "video.json"))
    slides = _slides(_list(_json(path, "slides.json"), "slides.json"), path, video.duration_s)
    moments = _moments(
        _list(_json(path, "moments.json"), "moments.json"),
        video.duration_s,
        {slide.idx for slide in slides},
    )
    return Bundle(video, slides, moments)


def _json(bundle: Path, name: str) -> object:
    try:
        text = (bundle / name).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise BundleError(f"{name}: missing") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise BundleError(f"{name}: not valid JSON ({error})") from None


def _list(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise BundleError(f"{where}: expected a list")
    return value


def _object(value: object, keys: frozenset[str], where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise BundleError(f"{where}: expected an object")
    if value.keys() != keys:
        missing, unexpected = sorted(keys - value.keys()), sorted(value.keys() - keys)
        raise BundleError(f"{where}: missing {missing}, unexpected {unexpected}")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise BundleError(f"{where}: expected a string")
    return value


def _optional_text(value: object, where: str) -> str | None:
    return None if value is None else _text(value, where)


def _matching(value: object, pattern: re.Pattern[str], expected: str, where: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise BundleError(f"{where}: expected {expected}")
    return value


def _number(value: object, where: str) -> float:
    # bool is a subclass of int, and json accepts NaN and Infinity.
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise BundleError(f"{where}: expected a finite number")
    return float(value)


def _index(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BundleError(f"{where}: expected a non-negative integer")
    return value


def _span(start: float, end: float, duration_s: float, where: str) -> tuple[float, float]:
    if not 0 <= start < end <= duration_s:
        raise BundleError(f"{where}: [{start}, {end}] is not a span inside [0, {duration_s}]")
    return start, end


def _video(value: object) -> VideoMeta:
    raw = _object(value, VIDEO_KEYS, "video.json")
    visibility = _text(raw["visibility"], "video.json.visibility")
    if visibility not in VISIBILITIES:
        raise BundleError("video.json.visibility: expected public or private")
    duration_s = _number(raw["duration_s"], "video.json.duration_s")
    if duration_s <= 0:
        raise BundleError("video.json.duration_s: expected a positive number")
    return VideoMeta(
        slug=_matching(raw["slug"], _SLUG, "a slug", "video.json.slug"),
        corpus=_matching(raw["corpus"], _SLUG, "a slug", "video.json.corpus"),
        visibility=visibility,
        title=_text(raw["title"], "video.json.title"),
        source_url=_optional_text(raw["source_url"], "video.json.source_url"),
        license=_optional_text(raw["license"], "video.json.license"),
        attribution=_optional_text(raw["attribution"], "video.json.attribution"),
        duration_s=duration_s,
        content_sha256=_matching(
            raw["content_sha256"], _SHA256, "64 lowercase hex digits", "video.json.content_sha256"
        ),
    )


def _slides(items: list[object], bundle: Path, duration_s: float) -> tuple[BundleSlide, ...]:
    slides: list[BundleSlide] = []
    seen: set[int] = set()
    for n, item in enumerate(items):
        where = f"slides.json[{n}]"
        raw = _object(item, SLIDE_KEYS, where)
        idx = _index(raw["idx"], f"{where}.idx")
        if idx in seen:
            raise BundleError(f"{where}.idx: duplicate {idx}")
        seen.add(idx)
        keyframe = _matching(
            raw["keyframe"], _KEYFRAME, "keyframes/<name>.png|jpg|webp", f"{where}.keyframe"
        )
        if not (bundle / keyframe).is_file():
            raise BundleError(f"{where}.keyframe: no such file")
        intervals = tuple(
            _interval(interval, duration_s, f"{where}.intervals[{k}]")
            for k, interval in enumerate(_list(raw["intervals"], f"{where}.intervals"))
        )
        slides.append(
            BundleSlide(idx, keyframe, _text(raw["ocr_text"], f"{where}.ocr_text"), intervals)
        )
    return tuple(slides)


def _interval(value: object, duration_s: float, where: str) -> tuple[float, float]:
    pair = _list(value, where)
    if len(pair) != 2:
        raise BundleError(f"{where}: expected [start, end]")
    return _span(_number(pair[0], where), _number(pair[1], where), duration_s, where)


def _moments(
    items: list[object], duration_s: float, slide_idxs: set[int]
) -> tuple[BundleMoment, ...]:
    moments: list[BundleMoment] = []
    for n, item in enumerate(items):
        where = f"moments.json[{n}]"
        raw = _object(item, MOMENT_KEYS, where)
        start, end = _span(
            _number(raw["t_start_s"], f"{where}.t_start_s"),
            _number(raw["t_end_s"], f"{where}.t_end_s"),
            duration_s,
            where,
        )
        slide_idx = (
            None if raw["slide_idx"] is None else _index(raw["slide_idx"], f"{where}.slide_idx")
        )
        if slide_idx is not None and slide_idx not in slide_idxs:
            raise BundleError(f"{where}.slide_idx: no slide {slide_idx} in slides.json")
        text = _text(raw["text"], f"{where}.text")
        header = _text(raw["context_header"], f"{where}.context_header")
        moments.append(BundleMoment(start, end, slide_idx, text, header))
    by_start = sorted(range(len(moments)), key=lambda n: moments[n].t_start_s)
    for before, after in pairwise(by_start):
        if moments[after].t_start_s < moments[before].t_end_s:
            raise BundleError(f"moments.json[{after}]: overlaps moments.json[{before}]")
    return tuple(moments)

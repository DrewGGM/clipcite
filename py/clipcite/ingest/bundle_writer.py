"""Write the video bundle that `clipcite.index.bundle.read_bundle` reads.

Keyframes are already under `<out>/keyframes/` when the bundle is written; this module writes
the three JSON files and the context header of every moment.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from clipcite.align.moments import Moment
from clipcite.index.bundle import BundleSlide, VideoMeta

_HEADER_SEPARATOR = " — "
_HEADER_SLIDE_CHARS = 120


def context_header(course_title: str, video_title: str, slide_text: str) -> str:
    """Course, video and the first non-blank line of the slide text, whitespace collapsed, cut
    to 120 characters and stripped of the spaces the cut leaves at its end (docs/architecture.md,
    section 6). Without slide text, only the first two."""
    lines = (" ".join(line.split()) for line in slide_text.splitlines())
    first = next((line for line in lines if line), "")
    parts = [course_title, video_title, first[:_HEADER_SLIDE_CHARS].rstrip()]
    return _HEADER_SEPARATOR.join(part for part in parts if part)


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def write_bundle(
    out: Path,
    video: VideoMeta,
    slides: Sequence[BundleSlide],
    moments: Sequence[Moment],
    course_title: str,
) -> None:
    """video.json is removed first and written last, so a write cut short leaves no video.json.
    The pipeline also removes it before it rewrites the keyframes."""
    (out / "video.json").unlink(missing_ok=True)
    slide_text = {slide.idx: slide.ocr_text for slide in slides}
    _write_json(
        out / "slides.json",
        [
            {
                "idx": slide.idx,
                "keyframe": slide.keyframe,
                "ocr_text": slide.ocr_text,
                "intervals": [list(interval) for interval in slide.intervals],
            }
            for slide in slides
        ],
    )
    _write_json(
        out / "moments.json",
        [
            {
                "t_start_s": moment.t_start_s,
                "t_end_s": moment.t_end_s,
                "slide_idx": moment.slide_idx,
                "text": moment.text,
                "context_header": context_header(
                    course_title,
                    video.title,
                    "" if moment.slide_idx is None else slide_text[moment.slide_idx],
                ),
            }
            for moment in moments
        ],
    )
    _write_json(out / "video.json", asdict(video))

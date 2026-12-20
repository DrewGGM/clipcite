"""Slides of a video: where the screen changes and one keyframe per slide.

The video is decoded twice. The first pass keeps no image, only the time and the perceptual hash
distance of each sampled frame; once the slide intervals are known, the second pass saves the
keyframe of each one.
"""

import shutil
from bisect import bisect_left
from collections.abc import Iterator, Sequence
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from clipcite.ingest.frames import frame_distances, sample_frames

FPS = 1.0
KEYFRAME_MAX_SIDE = 1280
_WEBP_QUALITY = 80
# Bump when sampling or hashing changes; the decoder and the image library that read and hash the
# frames are part of the key.
SCREEN_VERSION = f"1:fps={FPS}:dhash64:av-{version('av')}:pillow-{version('pillow')}"
# Bump when the choice of the keyframe or the way it is saved changes.
KEYFRAMES_VERSION = f"1:middle:webp-q{_WEBP_QUALITY}-max{KEYFRAME_MAX_SIDE}"


def pick_keyframe[T](frames: Sequence[tuple[float, T]]) -> tuple[float, T]:
    """The middle frame of an interval (the later of the two middles for an even count).

    Generic in what goes with each time, so the pipeline can pick frame numbers before it
    decodes the images again."""
    return frames[len(frames) // 2]


def keyframe_numbers(times: Sequence[float], intervals: Sequence[tuple[float, float]]) -> list[int]:
    """Number of the keyframe of each interval among the sampled frames, given their times in
    order. An interval holds the frames from its start up to before its end; the last one also
    holds a frame at its end, which is the end of the video."""
    numbers = []
    for n, (start, end) in enumerate(intervals):
        last = n == len(intervals) - 1
        lo = bisect_left(times, start)
        hi = len(times) if last else bisect_left(times, end)
        _, number = pick_keyframe([(times[k], k) for k in range(lo, hi)])
        numbers.append(number)
    return numbers


def scan_screen(media: Path) -> tuple[list[float], list[int]]:
    """Times of the sampled frames and the distance between each pair of consecutive ones."""
    times: list[float] = []

    def images() -> Iterator[Image.Image]:
        for time_s, image in sample_frames(media, FPS):
            times.append(time_s)
            yield image

    distances = frame_distances(images())
    return times, distances


def keyframe_path(idx: int) -> str:
    """Path of the keyframe of slide `idx` inside the bundle."""
    return f"keyframes/{idx:03d}.webp"


def save_keyframe(image: Image.Image, path: Path) -> None:
    """WebP with the longer side cut to 1280 px; a smaller frame keeps its size."""
    keyframe = image.copy()
    keyframe.thumbnail((KEYFRAME_MAX_SIDE, KEYFRAME_MAX_SIDE))
    keyframe.save(path, "WEBP", quality=_WEBP_QUALITY)


def save_keyframes(media: Path, numbers: Sequence[int], bundle_dir: Path) -> None:
    """Save sampled frame `numbers[i]` at `keyframe_path(i)` in the bundle. Whatever an earlier
    run left under `keyframes/` is removed first."""
    out = bundle_dir / "keyframes"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    pending = {number: idx for idx, number in enumerate(numbers)}
    for n, (_, image) in enumerate(sample_frames(media, FPS)):
        if not pending:
            break
        if (idx := pending.pop(n, None)) is not None:
            save_keyframe(image, bundle_dir / keyframe_path(idx))

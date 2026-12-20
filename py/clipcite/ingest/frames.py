"""Frames of the shared screen, sampled at a fixed rate, and how much each differs from the last."""

import logging
from collections.abc import Iterable, Iterator
from itertools import pairwise
from pathlib import Path

import av
from PIL import Image

log = logging.getLogger("clipcite")

# Difference hash: 8 rows of 9 grey pixels give 64 bits, one per pair of neighbours.
_HASH_W, _HASH_H = 9, 8
# Frame times are rounded in the container; a frame this close to a mark is on screen at it.
_EPS_S = 1e-6


class MissingVideoError(ValueError):
    """The media file has no video track, or none of its frames has a time."""


class _Screen:
    """The image of the frame on screen, converted once however many marks it covers."""

    def __init__(self, crop: tuple[int, int, int, int] | None) -> None:
        self._crop = crop
        self._frame: av.VideoFrame | None = None
        self._image: Image.Image | None = None

    def image(self, frame: av.VideoFrame) -> Image.Image:
        if frame is not self._frame or self._image is None:
            image = frame.to_image()
            if self._crop:
                _check_crop(self._crop, image.size)
                image = image.crop(self._crop)
            self._frame, self._image = frame, image
        return self._image


def _check_crop(crop: tuple[int, int, int, int], size: tuple[int, int]) -> None:
    # Pillow pads a box that leaves the image with black, which would hide a wrong corpus setting.
    left, top, right, bottom = crop
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError(f"crop {crop} does not fit a frame of {size[0]}x{size[1]}")


def _timed_frames(container: av.container.InputContainer) -> Iterator[tuple[float, av.VideoFrame]]:
    """Frames of the first video track that carry a time. A damaged packet is skipped and
    counted; the frame before it stays on screen in its place."""
    skipped = 0
    for packet in container.demux(container.streams.video[0]):
        try:
            frames = packet.decode()
        except av.FFmpegError:
            skipped += 1
            continue
        for frame in frames:
            if frame.time is not None:
                yield frame.time, frame
    if skipped:
        log.warning("video_packets_skipped", extra={"packets": skipped})


def sample_frames(
    media: Path, fps: float = 1.0, crop: tuple[int, int, int, int] | None = None
) -> Iterator[tuple[float, Image.Image]]:
    """What is on screen at each multiple k / fps: the last frame shown at or before it, or the
    first frame for multiples before the stream starts. Times are pts-based from 0, the clock of
    the audio stage. `crop` is (left, top, right, bottom) in pixels: the shared-screen region of
    a corpus."""
    # Metadata such as a title in a legacy encoding must not stop the frames from being read.
    with av.open(str(media), metadata_errors="ignore") as container:
        if not container.streams.video:
            raise MissingVideoError
        container.streams.video[0].thread_type = "AUTO"
        screen = _Screen(crop)
        shown: av.VideoFrame | None = None
        shown_at = 0.0
        k = 0
        for time_s, frame in _timed_frames(container):
            # Marks before this frame still show the previous one; a gap repeats it.
            while k / fps < time_s - _EPS_S:
                yield k / fps, screen.image(shown or frame)
                k += 1
            shown, shown_at = frame, time_s
        if shown is None:
            raise MissingVideoError
        while k / fps <= shown_at + _EPS_S:
            yield k / fps, screen.image(shown)
            k += 1


def _dhash(image: Image.Image) -> int:
    grey = image.convert("L").resize((_HASH_W, _HASH_H), Image.Resampling.LANCZOS)
    pixels = grey.tobytes()
    bits = 0
    for row in range(_HASH_H):
        for col in range(_HASH_W - 1):
            left, right = pixels[row * _HASH_W + col], pixels[row * _HASH_W + col + 1]
            bits = bits << 1 | (left > right)
    return bits


def frame_distances(frames: Iterable[Image.Image]) -> list[int]:
    """Hamming distance between the 64-bit perceptual hashes of consecutive frames."""
    hashes = [_dhash(frame) for frame in frames]
    return [(a ^ b).bit_count() for a, b in pairwise(hashes)]

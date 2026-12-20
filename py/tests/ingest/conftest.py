"""Synthetic screen recordings: horizontal grey ramps, whose difference hashes are opposite when
one falls and the other rises."""

from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import av
import pytest
from PIL import Image

WIDTH, HEIGHT = 320, 180
Frames = list[tuple[int, Image.Image]]


def _ramp(falling: bool) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    for x in range(WIDTH):
        level = 255 - x * 255 // WIDTH if falling else x * 255 // WIDTH
        image.paste((level, level, level), (x, 0, x + 1, HEIGHT))
    return image


def _write_video(path: Path, frames: Frames) -> Path:
    """An MPEG-4 track at 5 fps whose frames carry the given pts, in fifths of a second."""
    with av.open(str(path), "w") as container:
        stream = container.add_stream("mpeg4", rate=5)
        stream.width, stream.height, stream.pix_fmt = WIDTH, HEIGHT, "yuv420p"
        stream.codec_context.time_base = Fraction(1, 5)
        for pts, image in frames:
            frame = av.VideoFrame.from_image(image)
            frame.pts = pts
            container.mux(stream.encode(frame))
        container.mux(stream.encode(None))
    return path


def _is_falling(image: Image.Image) -> bool:
    row = image.convert("L").tobytes()[: image.width]
    return row[0] > row[-1]


@pytest.fixture(scope="session")
def ramp() -> Callable[[bool], Image.Image]:
    return _ramp


@pytest.fixture(scope="session")
def write_video() -> Callable[[Path, Frames], Path]:
    return _write_video


@pytest.fixture(scope="session")
def is_falling() -> Callable[[Image.Image], bool]:
    return _is_falling


@pytest.fixture(scope="session")
def two_slides(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """10 s at 5 fps, no audio: a falling ramp for the first 5 s and a rising one after."""
    first, second = _ramp(falling=True), _ramp(falling=False)
    path = tmp_path_factory.mktemp("screen") / "slides.mp4"
    return _write_video(path, [(n, first if n < 25 else second) for n in range(50)])

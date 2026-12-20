from fractions import Fraction
from pathlib import Path

import av
import pytest
from PIL import Image

from clipcite.align.boundaries import detect_boundaries
from clipcite.ingest.frames import MissingVideoError, frame_distances, sample_frames

WIDTH, HEIGHT = 320, 180


def _slide(falling: bool) -> Image.Image:
    """A horizontal ramp: falling and rising ramps have opposite difference hashes."""
    image = Image.new("RGB", (WIDTH, HEIGHT))
    for x in range(WIDTH):
        level = 255 - x * 255 // WIDTH if falling else x * 255 // WIDTH
        image.paste((level, level, level), (x, 0, x + 1, HEIGHT))
    return image


def _write_video(path: Path, frames: list[tuple[int, Image.Image]]) -> Path:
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
    row = image.convert("L").tobytes()[:WIDTH]
    return row[0] > row[-1]


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """10 s at 5 fps: one slide for the first 5 s and another for the last 5 s."""
    first, second = _slide(falling=True), _slide(falling=False)
    path = tmp_path_factory.mktemp("frames") / "slides.mp4"
    return _write_video(path, [(n, first if n < 25 else second) for n in range(50)])


def test_samples_one_frame_per_second(video: Path) -> None:
    frames = list(sample_frames(video, fps=1.0))
    assert [t for t, _ in frames] == [float(t) for t in range(10)]
    assert {image.size for _, image in frames} == {(WIDTH, HEIGHT)}


def test_crop_keeps_only_the_shared_screen(video: Path) -> None:
    _, whole = next(sample_frames(video, fps=1.0))
    _, image = next(sample_frames(video, fps=1.0, crop=(160, 30, 320, 120)))
    assert image.size == (160, 90)
    assert image.tobytes() == whole.crop((160, 30, 320, 120)).tobytes()


def test_crop_outside_the_frame_is_rejected(video: Path) -> None:
    with pytest.raises(ValueError, match="does not fit"):
        next(sample_frames(video, fps=1.0, crop=(0, 0, WIDTH + 1, HEIGHT)))


def test_a_gap_in_the_stream_keeps_the_last_frame_on_screen(tmp_path: Path) -> None:
    # A screen recorder that sends no frames while the screen is still: the first slide from 0 s
    # to 1 s, nothing until the second slide at 10 s.
    first, second = _slide(falling=True), _slide(falling=False)
    frames = [(n, first) for n in range(6)] + [(n, second) for n in range(50, 101)]
    path = _write_video(tmp_path / "hueco.mp4", frames)

    sampled = list(sample_frames(path, fps=1.0))

    assert [t for t, _ in sampled] == [float(t) for t in range(21)]
    assert [_is_falling(image) for _, image in sampled] == [True] * 10 + [False] * 11
    distances = frame_distances(image for _, image in sampled)
    assert detect_boundaries(distances, fps=1.0) == [10.0]


def test_media_without_video_fails_with_its_own_error(tmp_path: Path) -> None:
    path = tmp_path / "solo-audio.mkv"
    with av.open(str(path), "w") as container:
        stream = container.add_stream("pcm_s16le", rate=16_000, layout="mono")
        frame = av.AudioFrame(format="s16", layout="mono", samples=1_600)
        frame.planes[0].update(bytes(3_200))
        frame.rate, frame.pts = 16_000, 0
        for packet in stream.encode(frame):
            container.mux(packet)
    with pytest.raises(MissingVideoError):
        next(sample_frames(path))


def test_distances_spike_only_where_the_slide_changes(video: Path) -> None:
    distances = frame_distances(image for _, image in sample_frames(video, fps=1.0))
    assert len(distances) == 9
    assert distances[4] == 64
    assert max(distances[:4] + distances[5:]) <= 2


def test_identical_frames_are_at_distance_zero() -> None:
    assert frame_distances([_slide(True), _slide(True)]) == [0]
    assert frame_distances([_slide(True)]) == []

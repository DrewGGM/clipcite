from collections.abc import Callable
from pathlib import Path

import av
import pytest
from PIL import Image

from clipcite.align.boundaries import detect_boundaries
from clipcite.ingest.frames import MissingVideoError, frame_distances, sample_frames

Ramp = Callable[[bool], Image.Image]


def test_samples_one_frame_per_second(two_slides: Path, ramp: Ramp) -> None:
    frames = list(sample_frames(two_slides, fps=1.0))
    assert [t for t, _ in frames] == [float(t) for t in range(10)]
    assert {image.size for _, image in frames} == {ramp(True).size}


def test_crop_keeps_only_the_shared_screen(two_slides: Path) -> None:
    _, whole = next(sample_frames(two_slides, fps=1.0))
    _, image = next(sample_frames(two_slides, fps=1.0, crop=(160, 30, 320, 120)))
    assert image.size == (160, 90)
    assert image.tobytes() == whole.crop((160, 30, 320, 120)).tobytes()


def test_crop_outside_the_frame_is_rejected(two_slides: Path, ramp: Ramp) -> None:
    width, height = ramp(True).size
    with pytest.raises(ValueError, match="does not fit"):
        next(sample_frames(two_slides, fps=1.0, crop=(0, 0, width + 1, height)))


def test_a_gap_in_the_stream_keeps_the_last_frame_on_screen(
    tmp_path: Path,
    ramp: Ramp,
    write_video: Callable[[Path, list[tuple[int, Image.Image]]], Path],
    is_falling: Callable[[Image.Image], bool],
) -> None:
    # A screen recorder that sends no frames while the screen is still: the first slide from 0 s
    # to 1 s, nothing until the second slide at 10 s.
    first, second = ramp(True), ramp(False)
    frames = [(n, first) for n in range(6)] + [(n, second) for n in range(50, 101)]
    path = write_video(tmp_path / "hueco.mp4", frames)

    sampled = list(sample_frames(path, fps=1.0))

    assert [t for t, _ in sampled] == [float(t) for t in range(21)]
    assert [is_falling(image) for _, image in sampled] == [True] * 10 + [False] * 11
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


def test_distances_spike_only_where_the_slide_changes(two_slides: Path) -> None:
    distances = frame_distances(image for _, image in sample_frames(two_slides, fps=1.0))
    assert len(distances) == 9
    assert distances[4] == 64
    assert max(distances[:4] + distances[5:]) <= 2


def test_identical_frames_are_at_distance_zero(ramp: Ramp) -> None:
    assert frame_distances([ramp(True), ramp(True)]) == [0]
    assert frame_distances([ramp(True)]) == []

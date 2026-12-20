from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

from clipcite.ingest.slides import (
    keyframe_numbers,
    keyframe_path,
    pick_keyframe,
    save_keyframe,
    save_keyframes,
    scan_screen,
)


def test_keyframe_is_the_middle_frame_of_the_interval() -> None:
    assert pick_keyframe([(0.0, "a"), (1.0, "b"), (2.0, "c")]) == (1.0, "b")
    assert pick_keyframe([(4.0, "a"), (5.0, "b"), (6.0, "c"), (7.0, "d")]) == (6.0, "c")
    assert pick_keyframe([(3.0, "a")]) == (3.0, "a")


def test_keyframe_numbers_pick_the_middle_frame_of_each_interval() -> None:
    times = [float(t) for t in range(10)]
    assert keyframe_numbers(times, [(0.0, 5.0), (5.0, 10.0)]) == [2, 7]
    # The end of the last interval is the end of the video, which the last frame may reach:
    # frames 3 to 8 are six, so the middle one is 6, not 5.
    assert keyframe_numbers(times[:9], [(0.0, 3.0), (3.0, 8.0)]) == [1, 6]


def test_scan_records_one_time_and_one_distance_per_sampled_frame(two_slides: Path) -> None:
    times, distances = scan_screen(two_slides)
    assert times == [float(t) for t in range(10)]
    assert len(distances) == 9
    assert distances.index(max(distances)) == 4


@pytest.mark.parametrize(
    ("size", "saved"),
    [((1920, 1080), (1280, 720)), ((1080, 1920), (720, 1280)), ((1280, 720), (1280, 720))],
)
def test_keyframe_is_saved_as_webp_with_its_longer_side_at_1280(
    tmp_path: Path, size: tuple[int, int], saved: tuple[int, int]
) -> None:
    path = tmp_path / "000.webp"
    save_keyframe(Image.new("RGB", size, "white"), path)
    with Image.open(path) as image:
        assert image.format == "WEBP"
        assert image.size == saved


def test_a_frame_smaller_than_1280_is_not_enlarged(tmp_path: Path) -> None:
    path = tmp_path / "000.webp"
    save_keyframe(Image.new("RGB", (640, 360), "white"), path)
    with Image.open(path) as image:
        assert image.size == (640, 360)


def test_save_keyframes_writes_the_chosen_frames_in_slide_order(
    two_slides: Path, tmp_path: Path, is_falling: Callable[[Image.Image], bool]
) -> None:
    save_keyframes(two_slides, [2, 7], tmp_path)

    shown = []
    for idx in range(2):
        with Image.open(tmp_path / keyframe_path(idx)) as image:
            shown.append(is_falling(image))
    assert keyframe_path(1) == "keyframes/001.webp"
    assert shown == [True, False]


def test_save_keyframes_replaces_what_an_earlier_run_left(two_slides: Path, tmp_path: Path) -> None:
    save_keyframes(two_slides, [1, 3, 7], tmp_path)
    save_keyframes(two_slides, [2], tmp_path)
    assert sorted(path.name for path in (tmp_path / "keyframes").iterdir()) == ["000.webp"]

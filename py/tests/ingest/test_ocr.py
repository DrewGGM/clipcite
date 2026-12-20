import subprocess

import pytest
from PIL import Image, ImageDraw, ImageFont

from clipcite.ingest.ocr import OcrError, ocr_slide, ocr_version


def _slide_with(lines: list[str]) -> Image.Image:
    image = Image.new("RGB", (1280, 720), "white")
    draw = ImageDraw.Draw(image)
    # Pillow's own font, so the test needs no system fonts. Accented letters drawn with it do
    # not read back reliably, so assertions use unaccented words.
    font = ImageFont.load_default(size=56)
    for n, line in enumerate(lines):
        draw.text((80, 120 + n * 110), line, fill="black", font=font)
    return image


def test_reads_the_text_of_a_generated_slide() -> None:
    assert "binaria" in ocr_slide(_slide_with(["Búsqueda binaria: O(log n)"]))


def test_keeps_one_line_per_line_of_the_slide_without_blank_lines() -> None:
    text = ocr_slide(_slide_with(["Claves primarias", "", "Tablas y columnas"]))
    lines = text.splitlines()
    assert len(lines) == 2
    assert "primarias" in lines[0]
    assert "columnas" in lines[1]


def test_a_blank_slide_has_no_text() -> None:
    assert ocr_slide(Image.new("RGB", (640, 360), "white")) == ""


def test_an_engine_failure_is_raised_without_its_output() -> None:
    with pytest.raises(OcrError) as error:
        ocr_slide(Image.new("RGB", (64, 64), "white"), lang="no-such-language")
    assert str(error.value) == "tesseract exited with code 1"


def test_an_engine_that_hangs_fails_instead_of_stalling(monkeypatch: pytest.MonkeyPatch) -> None:
    def hung(*_: object, **__: object) -> None:
        raise subprocess.TimeoutExpired("tesseract", 120)

    monkeypatch.setattr(subprocess, "run", hung)
    with pytest.raises(OcrError, match="did not finish"):
        ocr_slide(Image.new("RGB", (64, 64), "white"))


def test_the_engine_version_is_part_of_the_stage_version() -> None:
    assert ocr_version("spa").startswith("1:tesseract ")
    assert ocr_version("spa").endswith(":spa:psm3")

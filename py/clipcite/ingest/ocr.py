"""Text of a slide, read by the Tesseract engine installed on the system.

Tesseract runs as a separate process that reads a PNG on stdin and writes UTF-8 text on stdout,
so no binding to its library is needed. It is looked up on PATH and, on Windows, in the
directory its installer uses by default, which the installer does not add to PATH.
"""

import io
import os
import shutil
import subprocess
import sys
from functools import cache
from pathlib import Path

from PIL import Image

# Bump when the call to the engine or the clean-up of its output changes.
_OCR_RULES = 1
# The lectures are in Spanish; CONTRIBUTING.md says how to install its language data.
OCR_LANG = "spa"
# Fully automatic page segmentation: a slide mixes titles, bullets and captions.
_PSM = "3"
# Six slides took 1.9 s in all (docs/open-questions.md, T-012); a hung engine must fail the
# stage, not stall the pipeline.
_TIMEOUT_S = 120


class OcrError(RuntimeError):
    """The engine failed. Its output is left out: it may describe a private slide."""


@cache
def _tesseract() -> str:
    found = shutil.which("tesseract")
    if found:
        return found
    if sys.platform == "win32":
        default = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Tesseract-OCR")
        if (default / "tesseract.exe").is_file():
            return str(default / "tesseract.exe")
    raise FileNotFoundError("tesseract is not installed")


def _run(args: list[str], stdin: bytes = b"") -> bytes:
    try:
        result = subprocess.run(  # noqa: S603 -- the engine's own path and fixed options
            [_tesseract(), *args], input=stdin, capture_output=True, timeout=_TIMEOUT_S
        )
    except subprocess.TimeoutExpired:
        raise OcrError(f"tesseract did not finish in {_TIMEOUT_S} s") from None
    if result.returncode != 0:
        raise OcrError(f"tesseract exited with code {result.returncode}")
    return result.stdout


@cache
def ocr_version(lang: str) -> str:
    """Stage version: the rules here, the engine's version line, the language and the layout
    mode. The language data files are not part of it."""
    engine = _run(["--version"]).decode("utf-8").splitlines()[0].strip()
    return f"{_OCR_RULES}:{engine}:{lang}:psm{_PSM}"


def ocr_slide(image: Image.Image, lang: str = OCR_LANG) -> str:
    """One line per line of text on the slide, with runs of whitespace collapsed and blank
    lines dropped."""
    png = io.BytesIO()
    image.save(png, "PNG")
    text = _run(["stdin", "stdout", "-l", lang, "--psm", _PSM], png.getvalue()).decode("utf-8")
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)

"""Draw the keyframes of the synthetic `mini` bundles from their slides.json.

The bundles beside this script are invented: there is no audio or video, so each
content_sha256 is the SHA-256 of "<corpus>/<slug>". A keyframe is a flat slide with a title
bar and one bar per further line of its text; the text itself lives in slides.json.

Regenerate after editing a slides.json: `uv run python -I py/tests/fixtures/mini/make_keyframes.py`.
"""

import json
import struct
import zlib
from pathlib import Path

WIDTH, HEIGHT = 320, 180
BACKGROUND = (248, 246, 240)
INK = (60, 60, 70)
ACCENTS = [(31, 119, 180), (214, 39, 40), (44, 160, 44), (148, 103, 189)]
CHAR_W, MARGIN, TITLE_H, LINE_H, LINE_GAP = 8, 16, 28, 10, 14


def _bars(idx: int, ocr_text: str) -> list[tuple[int, int, int, int, tuple[int, int, int]]]:
    """Rectangles (x, y, width, height, colour) standing for the lines of the slide."""
    title, *lines = ocr_text.splitlines()
    bars = [(0, 0, WIDTH, TITLE_H + 2 * MARGIN, ACCENTS[idx % len(ACCENTS)])]
    bars.append((MARGIN, MARGIN, min(len(title) * CHAR_W, WIDTH - 2 * MARGIN), TITLE_H, INK))
    top = TITLE_H + 3 * MARGIN
    for n, line in enumerate(lines):
        width = min(len(line) * CHAR_W // 2, WIDTH - 2 * MARGIN)
        bars.append((MARGIN, top + n * (LINE_H + LINE_GAP), width, LINE_H, INK))
    return bars


def keyframe_png(idx: int, ocr_text: str) -> bytes:
    pixels = [bytearray(bytes(BACKGROUND) * WIDTH) for _ in range(HEIGHT)]
    for x, y, width, height, colour in _bars(idx, ocr_text):
        for row in pixels[y : y + height]:
            row[3 * x : 3 * (x + width)] = bytes(colour) * width
    # Filter byte 0 (none) before every scanline, as the PNG format requires.
    raw = b"".join(b"\x00" + bytes(row) for row in pixels)
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + b"".join(
        _chunk(kind, body)
        for kind, body in ((b"IHDR", header), (b"IDAT", zlib.compress(raw, 9)), (b"IEND", b""))
    )


def _chunk(kind: bytes, body: bytes) -> bytes:
    crc = zlib.crc32(kind + body)
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)


def main() -> None:
    for slides_json in sorted(Path(__file__).parent.glob("*/slides.json")):
        for slide in json.loads(slides_json.read_text(encoding="utf-8")):
            target = slides_json.parent / slide["keyframe"]
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(keyframe_png(slide["idx"], slide["ocr_text"]))


if __name__ == "__main__":
    main()

"""Stage cache: a stage's output is reused while the video and the stage version are the same.

The key is the SHA-256 of the video plus the stage name and version (docs/architecture.md,
indexing pipeline). It lives in a stamp file next to the output, written only after the output is
complete, so an interrupted stage runs again.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        while chunk := media.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _stamp(out: Path) -> Path:
    return out.with_name(out.name + ".stage.json")


def _key(video_sha: str, stage: str, version: str) -> dict[str, str]:
    return {"video_sha256": video_sha, "stage": stage, "version": version}


def stage_cached(video_sha: str, stage: str, version: str, out: Path) -> bool:
    try:
        stamp = json.loads(_stamp(out).read_text(encoding="utf-8"))
    # A stamp that is not valid UTF-8 or JSON (JSONDecodeError is a ValueError) is a miss.
    except (FileNotFoundError, ValueError):
        return False
    return out.exists() and stamp == _key(video_sha, stage, version)


def run_stage(
    video_sha: str, stage: str, version: str, out: Path, build: Callable[[Path], object]
) -> bool:
    """Build out unless it is cached; True when the stage did the work."""
    if stage_cached(video_sha, stage, version, out):
        return False
    _stamp(out).unlink(missing_ok=True)
    build(out)
    _stamp(out).write_text(json.dumps(_key(video_sha, stage, version)), encoding="utf-8")
    return True

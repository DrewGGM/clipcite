"""Real transcription on the local GPU (`uv run pytest -m gpu`).

CLIPCITE_ASR_CLIP points to a 60 s clip in Spanish from a CC BY lecture (docs/open-questions.md,
T-009); the clip is never versioned. It goes through the audio stage first, as `clipcite ingest asr`
does. The GPU is shared, so the VRAM figure is the peak of the device's used memory
minus its value right before the model loads; per-process figures are not available under WDDM.
"""

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from clipcite.ingest.asr import transcribe
from clipcite.ingest.audio import extract_audio

pytestmark = pytest.mark.gpu


def _gpu_used_mib() -> int:
    nvidia_smi = shutil.which("nvidia-smi")
    assert nvidia_smi is not None
    out = subprocess.run(  # noqa: S603 -- fixed argv
        [nvidia_smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return int(out.split()[0])


def test_transcribes_a_minute_of_spanish(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clip = os.environ.get("CLIPCITE_ASR_CLIP")
    if not clip:
        pytest.fail("set CLIPCITE_ASR_CLIP to a 60 s Spanish clip")
    audio = extract_audio(Path(clip), tmp_path / "audio.wav")
    baseline = _gpu_used_mib()
    peak = baseline
    done = threading.Event()
    failures: list[Exception] = []

    def watch() -> None:
        nonlocal peak
        try:
            while not done.is_set():
                peak = max(peak, _gpu_used_mib())
                time.sleep(0.2)
        except Exception as error:  # re-raised in the test thread below
            failures.append(error)

    watcher = threading.Thread(target=watch)
    watcher.start()
    started = time.monotonic()
    try:
        transcript = transcribe(audio)
    finally:
        done.set()
        watcher.join()
    seconds = time.monotonic() - started
    if failures:
        raise failures[0]

    with capsys.disabled():
        sys.stdout.write(
            f"\nasr gpu: {len(transcript.words)} words, {seconds:.1f} s, "
            f"peak VRAM over baseline {peak - baseline} MiB (baseline {baseline} MiB)\n"
        )
    assert len(transcript.words) >= 80
    assert all(0 <= w.s <= w.e for w in transcript.words)

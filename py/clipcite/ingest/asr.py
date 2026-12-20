"""Transcription with a time for every word.

`transcribe` runs the speech model on the local GPU and hands its raw output to `normalize`, a pure
function that turns whatever the model returned into a transcript the alignment can trust: words in
order, no negative times, every word ending at or after its start and no later than the end of the
video. Times are seconds from the start of the video.
"""

import json
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any

# The CTranslate2 conversion of Whisper large-v3, pinned to a commit of its repository.
ASR_MODEL = "Systran/faster-whisper-large-v3"
ASR_REVISION = "edaa852ec7e145841d8ffdb056a99866b5f0a478"
_COMPUTE_TYPE = "float16"
_DECODING = {
    "word_timestamps": True,
    "vad_filter": True,
    # Feeding the previous text back makes long lectures loop on a repeated phrase.
    "condition_on_previous_text": False,
}
# Bump when `normalize` changes what it keeps or how it repairs times.
_NORMALIZE_VERSION = 1
# The decoding defaults left unset here (beam size, temperatures, the voice filter and its
# weights) belong to the installed faster-whisper and CTranslate2, so their versions are part of
# the key too: upgrading either one transcribes again.
ASR_VERSION = (
    f"{_NORMALIZE_VERSION}:{ASR_MODEL}@{ASR_REVISION}:{_COMPUTE_TYPE}:"
    f"{json.dumps(_DECODING, sort_keys=True)}:"
    f"faster-whisper-{version('faster-whisper')}:ctranslate2-{version('ctranslate2')}"
)


@dataclass(frozen=True)
class Word:
    w: str
    s: float
    e: float
    p: float


@dataclass(frozen=True)
class Segment:
    s: float
    e: float
    text: str


@dataclass(frozen=True)
class Transcript:
    lang: str
    words: list[Word]
    segments: list[Segment]


def _clamp_span(start: float, end: float, duration_s: float) -> tuple[float, float]:
    s = min(max(start, 0.0), duration_s)
    return s, min(max(end, s), duration_s)


def normalize(
    raw_segments: Sequence[Mapping[str, Any]], duration_s: float, lang: str
) -> Transcript:
    """Raw segments are dicts with start, end, text and words (word, start, end, probability)."""
    words: list[Word] = []
    segments: list[Segment] = []
    for raw in raw_segments:
        text = str(raw["text"]).strip()
        if text:
            segments.append(Segment(*_clamp_span(raw["start"], raw["end"], duration_s), text))
        for raw_word in raw["words"]:
            token = str(raw_word["word"]).strip()
            if not token:
                continue
            s, e = _clamp_span(raw_word["start"], raw_word["end"], duration_s)
            p = min(max(float(raw_word["probability"]), 0.0), 1.0)
            words.append(Word(token, s, e, p))
    # Stable sorts: words with the same start and end keep the order the model gave them.
    words.sort(key=lambda word: (word.s, word.e))
    segments.sort(key=lambda segment: (segment.s, segment.e))
    return Transcript(lang, words, segments)


def _expose_cublas() -> None:
    """CTranslate2 loads cuBLAS by name at the first GPU call; on Windows the DLL comes from the
    nvidia-cublas-cu12 wheel (pyproject.toml), whose directory is not on the search path."""
    if sys.platform != "win32":
        return
    import nvidia.cublas

    dll_dir = str(Path(next(iter(nvidia.cublas.__path__))) / "bin")
    if dll_dir not in os.environ["PATH"].split(os.pathsep):
        os.environ["PATH"] = dll_dir + os.pathsep + os.environ["PATH"]


def transcribe(media: Path, lang: str = "es") -> Transcript:
    # Imported here so that the rest of the pipeline and its tests do not load CTranslate2.
    from faster_whisper import WhisperModel

    _expose_cublas()

    model = WhisperModel(
        ASR_MODEL, device="cuda", compute_type=_COMPUTE_TYPE, revision=ASR_REVISION
    )
    segments, info = model.transcribe(str(media), language=lang, **_DECODING)
    raw = [
        {
            "start": segment.start,
            "end": segment.end,
            "text": segment.text,
            "words": [
                {"word": w.word, "start": w.start, "end": w.end, "probability": w.probability}
                for w in segment.words
            ],
        }
        for segment in segments
    ]
    return normalize(raw, info.duration, lang)


def write_transcript(path: Path, transcript: Transcript) -> None:
    # Through a partial file, so a run cut short never leaves a truncated transcript.
    partial = path.with_name(path.name + ".partial")
    partial.write_text(json.dumps(asdict(transcript), ensure_ascii=False), encoding="utf-8")
    partial.replace(path)

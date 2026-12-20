"""Audio track of a video as 16 kHz mono PCM, the input the speech model expects."""

import logging
import wave
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path

import av

log = logging.getLogger("clipcite")

SAMPLE_RATE = 16_000
# PyAV bundles the FFmpeg decoders and resampler, so its version is part of the key.
AUDIO_VERSION = f"2:pcm_s16le-16000-mono:av-{version('av')}"
# Gaps and overlaps up to 20 ms are resampler latency and timestamp rounding, not missing audio.
_TOLERANCE = SAMPLE_RATE // 50


class MissingAudioError(ValueError):
    """The media file has no audio track, or none of its packets decodes."""


class _PcmWriter:
    """Resamples and writes frames so that sample n of the output is second n / SAMPLE_RATE of
    the video."""

    def __init__(self, wav: wave.Wave_write) -> None:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        self._wav = wav
        self._resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        self._written = 0
        self._skip = 0

    def add(self, frame: av.AudioFrame | None) -> None:
        """None flushes the samples the resampler still holds."""
        if frame is not None and frame.time is not None:
            self._align(frame.time)
        for chunk in self._resampler.resample(frame):
            self._write(chunk)

    def _align(self, time_s: float) -> None:
        """Called before the samples that start at time_s: fill a gap with silence, or drop
        what overlaps samples already written."""
        expected = round(time_s * SAMPLE_RATE)
        if expected - self._written > _TOLERANCE:
            self._wav.writeframes(bytes(2 * (expected - self._written)))
            self._written = expected
        elif self._written - expected > _TOLERANCE:
            self._skip = self._written - expected

    def _write(self, frame: av.AudioFrame) -> None:
        pcm = frame.to_ndarray().tobytes()
        drop = min(self._skip, len(pcm) // 2)
        self._skip -= drop
        self._wav.writeframes(pcm[2 * drop :])
        self._written += len(pcm) // 2 - drop


class _Decoder:
    """Frames of the first audio track. A damaged packet is skipped and counted; the clock in
    _PcmWriter fills its place with silence."""

    def __init__(self, container: av.container.InputContainer) -> None:
        self._container = container
        self.decoded = 0
        self.skipped = 0

    def frames(self) -> Iterator[av.AudioFrame]:
        for packet in self._container.demux(self._container.streams.audio[0]):
            try:
                frames = packet.decode()
            except av.FFmpegError:
                self.skipped += 1
                continue
            self.decoded += len(frames)
            yield from frames


def extract_audio(media: Path, out: Path) -> Path:
    """Sample n of the output is second n / SAMPLE_RATE of the video's timestamps (pts 0, not
    the container's start time). When the audio track starts later (common in MP4 and in clips
    cut without re-encoding) or skips ahead, the gap is filled with silence, so word times and
    frame times share one clock. The speech model's own decoder drops the timestamps, which is
    why this stage exists.
    """
    partial = out.with_name(out.name + ".partial")
    # Metadata such as a title in a legacy encoding must not stop the audio from being read.
    with av.open(str(media), metadata_errors="ignore") as container:
        if not container.streams.audio:
            raise MissingAudioError
        decoder = _Decoder(container)
        with wave.open(str(partial), "wb") as wav:
            pcm = _PcmWriter(wav)
            for frame in decoder.frames():
                pcm.add(frame)
            pcm.add(None)
    if not decoder.decoded:
        raise MissingAudioError
    if decoder.skipped:
        log.warning("audio_packets_skipped", extra={"packets": decoder.skipped})
    # A run cut short leaves only the partial file, never an incomplete out.
    partial.replace(out)
    return out

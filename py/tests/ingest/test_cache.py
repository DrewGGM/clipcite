import json
import math
import struct
import time
import wave
from array import array
from collections.abc import Callable
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path

import av
import pytest

from clipcite import cli
from clipcite.ingest.asr import ASR_VERSION, Segment, Transcript, Word
from clipcite.ingest.audio import AUDIO_VERSION, MissingAudioError, _PcmWriter, extract_audio
from clipcite.ingest.cache import file_sha256, run_stage, stage_cached

SHA = "a" * 64
# Invented text that must never reach a log line.
SPOKEN_WORD = "zarzamoraxyz"


def _write(content: str) -> Callable[[Path], None]:
    def build(out: Path) -> None:
        out.write_text(content, encoding="utf-8")

    return build


def test_stage_is_not_cached_before_it_runs(tmp_path: Path) -> None:
    assert not stage_cached(SHA, "asr", "1", tmp_path / "transcript.json")


def test_second_run_reuses_the_output(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"
    assert run_stage(SHA, "asr", "1", out, _write("first"))
    assert not run_stage(SHA, "asr", "1", out, _write("second"))
    assert out.read_text(encoding="utf-8") == "first"
    assert stage_cached(SHA, "asr", "1", out)


def test_changing_the_stage_version_invalidates_the_cache(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"
    run_stage(SHA, "asr", "1", out, _write("first"))
    assert not stage_cached(SHA, "asr", "2", out)
    assert run_stage(SHA, "asr", "2", out, _write("second"))
    assert out.read_text(encoding="utf-8") == "second"


def test_another_video_or_stage_is_not_a_hit(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"
    run_stage(SHA, "asr", "1", out, _write("first"))
    assert not stage_cached("b" * 64, "asr", "1", out)
    assert not stage_cached(SHA, "audio", "1", out)


def test_interrupted_stage_runs_again(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"

    def fail(_: Path) -> None:
        raise RuntimeError("cut short")

    run_stage(SHA, "asr", "1", out, _write("first"))
    with pytest.raises(RuntimeError):
        run_stage(SHA, "asr", "2", out, fail)
    assert not stage_cached(SHA, "asr", "1", out)
    assert not stage_cached(SHA, "asr", "2", out)
    assert run_stage(SHA, "asr", "2", out, _write("third"))
    assert out.read_text(encoding="utf-8") == "third"


def test_deleted_output_is_not_a_hit(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"
    run_stage(SHA, "asr", "1", out, _write("first"))
    out.unlink()
    assert not stage_cached(SHA, "asr", "1", out)


def test_file_sha256_hashes_the_content(tmp_path: Path) -> None:
    media = tmp_path / "clase.mp4"
    media.write_bytes(b"abc")
    assert file_sha256(media) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.fixture
def fake_models(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, int]:
    calls = {"audio": 0, "asr": 0}

    def extract_audio(_: Path, out: Path) -> Path:
        calls["audio"] += 1
        out.write_bytes(b"RIFF")
        return out

    def transcribe(_: Path) -> Transcript:
        calls["asr"] += 1
        return Transcript(
            "es", [Word(SPOKEN_WORD, 0.0, 0.5, 0.9)], [Segment(0.0, 0.5, SPOKEN_WORD)]
        )

    monkeypatch.setattr(cli, "extract_audio", extract_audio)
    monkeypatch.setattr(cli, "transcribe", transcribe)
    monkeypatch.setattr(cli, "DATA_DIR", tmp_path / "data")
    return calls


def _log_lines(err: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in err.splitlines()]


def test_cli_does_not_transcribe_twice(
    tmp_path: Path, fake_models: dict[str, int], capsys: pytest.CaptureFixture[str]
) -> None:
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")
    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 0
    capsys.readouterr()

    started = time.monotonic()
    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 0
    elapsed = time.monotonic() - started

    assert fake_models == {"audio": 1, "asr": 1}
    assert elapsed < 2.0
    stages = [line for line in _log_lines(capsys.readouterr().err) if line["event"] == "stage"]
    assert [(line["stage"], line["cached"]) for line in stages] == [
        ("audio", True),
        ("asr", True),
    ]
    written = tmp_path / "data" / "demo" / "clase-01" / "transcript.json"
    assert json.loads(written.read_text(encoding="utf-8"))["words"][0]["w"] == SPOKEN_WORD


def test_cli_logs_carry_no_transcribed_text(
    tmp_path: Path, fake_models: dict[str, int], capsys: pytest.CaptureFixture[str]
) -> None:
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")
    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 0
    err = capsys.readouterr().err
    assert SPOKEN_WORD not in err
    assert {"event": "transcribed", "words": 1}.items() <= _log_lines(err)[1].items()


@pytest.mark.parametrize(
    ("video", "corpus"), [("Clase 01.mp4", "demo"), ("clase-01.mp4", "../demo")]
)
def test_cli_rejects_names_that_are_not_slugs(
    tmp_path: Path, fake_models: dict[str, int], video: str, corpus: str
) -> None:
    assert cli.main(["ingest", "asr", str(tmp_path / video), "--corpus", corpus]) == 2
    assert fake_models == {"audio": 0, "asr": 0}
    assert not (tmp_path / "data").exists()


def _tone(samples: int, rate: int) -> bytes:
    """A 440 Hz tone, loud enough that no resampled sample of it is zero for long."""
    return array(
        "h", (int(8000 * math.sin(2 * math.pi * 440 * n / rate)) for n in range(samples))
    ).tobytes()


def _frame(pts: int, pcm: bytes, rate: int) -> av.AudioFrame:
    frame = av.AudioFrame(format="s16", layout="mono", samples=len(pcm) // 2)
    frame.planes[0].update(pcm)
    frame.rate, frame.time_base, frame.pts = rate, Fraction(1, rate), pts
    return frame


def _write_audio(
    path: Path,
    codec: str,
    rate: int,
    chunks: list[tuple[int, bytes]],
    latin1_title: str | None = None,
) -> Path:
    """A mono track whose frames start at the given pts, in samples."""
    with av.open(str(path), "w", metadata_encoding="latin-1") as container:
        if latin1_title:
            container.metadata["title"] = latin1_title
        stream = container.add_stream(codec, rate=rate, layout="mono")
        assert isinstance(stream, av.AudioStream)
        stream.codec_context.time_base = Fraction(1, rate)
        for pts, pcm in chunks:
            for packet in stream.encode(_frame(pts, pcm, rate)):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return path


def _samples(wav_path: Path) -> array[int]:
    with wave.open(str(wav_path)) as wav:
        return array("h", wav.readframes(wav.getnframes()))


def test_audio_stage_writes_16_khz_mono_pcm(tmp_path: Path) -> None:
    source = tmp_path / "tono.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(44_100)
        tone = (int(8000 * math.sin(n / 10)) for n in range(44_100 * 2))
        wav.writeframes(b"".join(struct.pack("<hh", v, v) for v in tone))

    out = extract_audio(source, tmp_path / "audio.wav")

    with wave.open(str(out)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 16_000)
        assert abs(wav.getnframes() - 32_000) < 400
    assert not (tmp_path / "audio.wav.partial").exists()


def test_audio_that_starts_late_is_padded_at_the_start(tmp_path: Path) -> None:
    # 44.1 kHz audio that starts at second 1 of the container.
    source = _write_audio(
        tmp_path / "tarde.mkv",
        "pcm_s16le",
        44_100,
        [(44_100 + n * 4_410, _tone(4_410, 44_100)) for n in range(20)],
    )
    samples = _samples(extract_audio(source, tmp_path / "audio.wav"))
    assert abs(len(samples) - 48_000) < 400
    assert not any(samples[:15_800])
    assert max(samples[16_400:17_000]) > 1_000


def test_a_gap_in_the_middle_of_the_track_is_filled_with_silence(tmp_path: Path) -> None:
    tone = _tone(8_000, 16_000)
    # Second 1 to 2 of the track is missing, as when a microphone drops out.
    source = _write_audio(
        tmp_path / "hueco.mkv", "pcm_s16le", 16_000, [(0, tone), (8_000, tone), (32_000, tone)]
    )
    samples = _samples(extract_audio(source, tmp_path / "audio.wav"))
    assert len(samples) == 40_000
    assert max(samples[15_000:16_000]) > 1_000
    assert not any(samples[16_100:31_900])
    assert max(samples[32_000:33_000]) > 1_000


def test_a_damaged_packet_is_skipped_without_shifting_the_rest(tmp_path: Path) -> None:
    source = _write_audio(
        tmp_path / "aac.mkv", "aac", 16_000, [(n * 1_024, _tone(1_024, 16_000)) for n in range(100)]
    )
    with av.open(str(source)) as container:
        packets = list(container.demux(container.streams.audio[0]))
    damaged = tmp_path / "danado.mkv"
    with av.open(str(source)) as original, av.open(str(damaged), "w") as container:
        stream = container.add_stream_from_template(original.streams.audio[0])
        for n, packet in enumerate(p for p in packets if p.size):
            out = av.Packet(b"\xff" * packet.size) if n == 50 else packet
            out.pts, out.dts, out.time_base = packet.pts, packet.dts, packet.time_base
            out.stream = stream
            container.mux(out)

    samples = _samples(extract_audio(damaged, tmp_path / "audio.wav"))
    assert len(samples) == 100 * 1_024
    # The damaged packet held frame 49 (AAC adds one frame of delay); silence takes its place.
    assert not any(samples[50_200:51_150])
    assert max(samples[51_300:52_000]) > 1_000


def test_media_without_audio_fails_with_its_own_error(tmp_path: Path) -> None:
    source = tmp_path / "mudo.mkv"
    with av.open(str(source), "w") as container:
        stream = container.add_stream("mpeg4", rate=1)
        stream.width, stream.height, stream.pix_fmt = 64, 64, "yuv420p"
        for packet in stream.encode(av.VideoFrame(64, 64, "yuv420p")):
            container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    with pytest.raises(MissingAudioError):
        extract_audio(source, tmp_path / "audio.wav")
    assert not (tmp_path / "audio.wav").exists()


def test_a_first_frame_before_zero_is_cut_to_the_video_clock(tmp_path: Path) -> None:
    # Containers such as MKV shift negative times to 0 when written, so the frames are fed directly.
    tone = _tone(8_000, 16_000)
    out = tmp_path / "audio.wav"
    with wave.open(str(out), "wb") as wav:
        pcm = _PcmWriter(wav)
        # Silence before 0 and a tone from 0: only the tone may reach the output.
        pcm.add(_frame(-8_000, bytes(16_000), 16_000))
        pcm.add(_frame(0, tone, 16_000))
        pcm.add(None)
    samples = _samples(out)
    assert len(samples) == 8_000
    assert samples[:2_000] == array("h", tone[:4_000])


def test_container_metadata_in_a_legacy_encoding_does_not_stop_the_stage(tmp_path: Path) -> None:
    source = _write_audio(
        tmp_path / "latin1.mkv",
        "pcm_s16le",
        16_000,
        [(0, _tone(8_000, 16_000))],
        latin1_title="Sesión 3",
    )
    with pytest.raises(UnicodeDecodeError):
        av.open(str(source)).close()
    assert len(_samples(extract_audio(source, tmp_path / "audio.wav"))) == 8_000


def test_library_versions_are_part_of_the_stage_versions() -> None:
    assert f"faster-whisper-{version('faster-whisper')}" in ASR_VERSION
    assert f"ctranslate2-{version('ctranslate2')}" in ASR_VERSION
    assert f"av-{version('av')}" in AUDIO_VERSION


def test_cli_stage_failure_is_logged_and_exits_1(
    tmp_path: Path,
    fake_models: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def broken(_: Path) -> Transcript:
        raise RuntimeError(f"CUDA failed on {SPOKEN_WORD}")

    monkeypatch.setattr(cli, "transcribe", broken)
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")

    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 1

    err = capsys.readouterr().err
    assert SPOKEN_WORD not in err
    assert {"event": "stage_failed", "stage": "asr", "error": "RuntimeError"}.items() <= (
        _log_lines(err)[-1].items()
    )
    assert not (tmp_path / "data" / "demo" / "clase-01" / "transcript.json").exists()


def test_cli_rejects_a_missing_file(tmp_path: Path, fake_models: dict[str, int]) -> None:
    assert cli.main(["ingest", "asr", str(tmp_path / "clase-01.mp4"), "--corpus", "demo"]) == 2
    assert not (tmp_path / "data").exists()


def test_cli_media_without_audio_is_logged_and_exits_1(
    tmp_path: Path,
    fake_models: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def silent(_: Path, __: Path) -> Path:
        raise MissingAudioError

    monkeypatch.setattr(cli, "extract_audio", silent)
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")

    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 1

    last = _log_lines(capsys.readouterr().err)[-1]
    assert {"event": "stage_failed", "stage": "audio", "error": "MissingAudioError"}.items() <= (
        last.items()
    )


def test_stamp_that_is_not_utf8_is_a_miss(tmp_path: Path) -> None:
    out = tmp_path / "transcript.json"
    run_stage(SHA, "asr", "1", out, _write("first"))
    (tmp_path / "transcript.json.stage.json").write_bytes(b"\xff\xfe")
    assert not stage_cached(SHA, "asr", "1", out)


def test_cli_new_audio_version_redoes_audio_and_transcript(
    tmp_path: Path, fake_models: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")
    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 0
    monkeypatch.setattr(cli, "AUDIO_VERSION", "new-audio")
    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 0
    assert fake_models == {"audio": 2, "asr": 2}


def test_cli_unreadable_video_is_logged_and_exits_1(
    tmp_path: Path,
    fake_models: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def locked(_: Path) -> str:
        raise PermissionError(f"{tmp_path} is locked")

    monkeypatch.setattr(cli, "file_sha256", locked)
    media = tmp_path / "clase-01.mp4"
    media.write_bytes(b"not really a video")

    assert cli.main(["ingest", "asr", str(media), "--corpus", "demo"]) == 1

    err = capsys.readouterr().err
    assert str(tmp_path) not in err
    assert fake_models == {"audio": 0, "asr": 0}
    last = _log_lines(err)[-1]
    expected = {"event": "stage_failed", "stage": "fingerprint", "error": "PermissionError"}
    assert expected.items() <= last.items()

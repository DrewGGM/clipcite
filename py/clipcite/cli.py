"""Entry point of the `clipcite` command."""

import argparse
import json
import logging
import os
import re
import sys
import time
from collections.abc import Callable, Sequence
from importlib.metadata import version
from pathlib import Path

import av

from clipcite.db.migrate import apply_migrations
from clipcite.index.bundle import BundleError
from clipcite.index.load import load_video
from clipcite.ingest.asr import ASR_VERSION, transcribe, write_transcript
from clipcite.ingest.audio import AUDIO_VERSION, extract_audio
from clipcite.ingest.cache import file_sha256, run_stage

DATA_DIR = Path("data")
# Corpus and video slugs become directories under data/, so no separators or dot segments.
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_RECORD_FIELDS = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None)))

log = logging.getLogger("clipcite")


class _JsonFormatter(logging.Formatter):
    """One JSON object per line: the message as event plus the fields passed in extra."""

    def format(self, record: logging.LogRecord) -> str:
        fields = {key: value for key, value in vars(record).items() if key not in _RECORD_FIELDS}
        return json.dumps({"level": record.levelname, "event": record.getMessage(), **fields})


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_JsonFormatter())
    log.handlers = [handler]
    log.setLevel(logging.INFO)
    log.propagate = False


def _print_version(_: argparse.Namespace) -> int:
    sys.stdout.write(f"{version('clipcite')}\n")
    return 0


def _migrate(_: argparse.Namespace) -> int:
    dsn = os.environ.get("CLIPCITE_DSN")
    if not dsn:
        sys.stderr.write("clipcite: CLIPCITE_DSN is not set; export it from .env\n")
        return 2
    for name in apply_migrations(dsn):
        sys.stdout.write(f"applied {name}\n")
    return 0


def _load(args: argparse.Namespace) -> int:
    dsn = os.environ.get("CLIPCITE_DSN")
    if not dsn:
        sys.stderr.write("clipcite: CLIPCITE_DSN is not set; export it from .env\n")
        return 2
    try:
        video_id = load_video(dsn, args.bundle_dir)
    except BundleError as error:
        sys.stderr.write(f"clipcite: rejected {args.bundle_dir}: {error}\n")
        return 1
    sys.stdout.write(f"loaded video {video_id} from {args.bundle_dir}\n")
    return 0


def _ingest_asr(args: argparse.Namespace) -> int:
    media: Path = args.video
    if not _SLUG.fullmatch(args.corpus) or not _SLUG.fullmatch(media.stem):
        sys.stderr.write("clipcite: corpus and video file name must be slugs ([a-z0-9-])\n")
        return 2
    if not media.is_file():
        sys.stderr.write(f"clipcite: no such file {media}\n")
        return 2
    workdir = DATA_DIR / args.corpus / media.stem
    try:
        workdir.mkdir(parents=True, exist_ok=True)
        video_sha = file_sha256(media)
    except OSError as error:
        log.error("stage_failed", extra={"stage": "fingerprint", "error": type(error).__name__})
        return 1
    audio = workdir / "audio.wav"

    def build_transcript(out: Path) -> None:
        transcript = transcribe(audio)
        write_transcript(out, transcript)
        log.info("transcribed", extra={"video": video_sha[:12], "words": len(transcript.words)})

    stages: list[tuple[str, str, Path, Callable[[Path], object]]] = [
        ("audio", AUDIO_VERSION, audio, lambda out: extract_audio(media, out)),
        # The transcript is made from audio.wav, so a new audio version re-transcribes too.
        ("asr", f"{ASR_VERSION}+{AUDIO_VERSION}", workdir / "transcript.json", build_transcript),
    ]
    for stage, stage_version, out, build in stages:
        if not _timed_stage(video_sha, stage, stage_version, out, build):
            return 1
    return 0


def _timed_stage(
    video_sha: str, stage: str, stage_version: str, out: Path, build: Callable[[Path], object]
) -> bool:
    """Run one stage; a system failure is logged with its stage and turns into exit code 1."""
    started = time.monotonic()
    try:
        ran = run_stage(video_sha, stage, stage_version, out, build)
    # ValueError covers MissingAudioError and CTranslate2 refusing the device or precision.
    except (OSError, RuntimeError, ValueError, av.FFmpegError) as error:
        # Records keep the error type only: a message can carry the path, metadata or
        # transcribed text of a private recording, and records are what gets shared.
        log.error(
            "stage_failed",
            extra={"stage": stage, "video": video_sha[:12], "error": type(error).__name__},
        )
        return False
    # Names, hashes and timings only: the transcript may come from a private recording.
    log.info(
        "stage",
        extra={
            "stage": stage,
            "video": video_sha[:12],
            "cached": not ran,
            "seconds": round(time.monotonic() - started, 3),
        },
    )
    return True


def main(argv: Sequence[str] | None = None) -> int:
    _configure_logging()
    parser = argparse.ArgumentParser(prog="clipcite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("version", help="print the installed clipcite version").set_defaults(
        run=_print_version
    )
    db_commands = commands.add_parser("db", help="manage the database").add_subparsers(
        dest="db_command", required=True
    )
    db_commands.add_parser("migrate", help="apply pending migrations").set_defaults(run=_migrate)
    index_commands = commands.add_parser("index", help="manage the index").add_subparsers(
        dest="index_command", required=True
    )
    load = index_commands.add_parser("load", help="load a video bundle, replacing earlier loads")
    load.add_argument("bundle_dir", type=Path, help="directory with video.json, slides.json, ...")
    load.set_defaults(run=_load)
    ingest_commands = commands.add_parser("ingest", help="run indexing stages").add_subparsers(
        dest="ingest_command", required=True
    )
    asr = ingest_commands.add_parser("asr", help="transcribe a video to data/<corpus>/<video>/")
    asr.add_argument("video", type=Path, help="media file; its name without extension is the slug")
    asr.add_argument("--corpus", required=True, help="corpus slug")
    asr.set_defaults(run=_ingest_asr)
    args = parser.parse_args(argv)
    result: int = args.run(args)
    return result

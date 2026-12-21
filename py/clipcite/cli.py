"""Entry point of the `clipcite` command."""

import argparse
import hashlib
import inspect
import json
import logging
import os
import sys
import time
import wave
from collections.abc import Callable, Sequence
from importlib.metadata import version
from pathlib import Path
from types import ModuleType
from typing import Any

import av
from PIL import Image

from clipcite.align import boundaries, moments
from clipcite.corpus.manifest import check_manifest
from clipcite.corpus.visibility import CorpusNotFoundError, PrivateCorpusError
from clipcite.db.migrate import apply_migrations
from clipcite.index.bundle import (
    SLUG,
    VISIBILITIES,
    BundleError,
    BundleSlide,
    VideoMeta,
    read_bundle,
)
from clipcite.index.embed import embed_corpus
from clipcite.index.export import export_corpus
from clipcite.index.load import load_video
from clipcite.ingest import bundle_writer
from clipcite.ingest.asr import ASR_VERSION, Segment, Word, transcribe, write_transcript
from clipcite.ingest.audio import AUDIO_VERSION, extract_audio
from clipcite.ingest.bundle_writer import write_bundle
from clipcite.ingest.cache import file_sha256, run_stage
from clipcite.ingest.ocr import OCR_LANG, ocr_slide, ocr_version
from clipcite.ingest.slides import (
    FPS,
    KEYFRAMES_VERSION,
    SCREEN_VERSION,
    keyframe_numbers,
    keyframe_path,
    save_keyframes,
    scan_screen,
)
from clipcite.providers.base import ProviderUnavailableError
from clipcite.providers.registry import ProviderError

DATA_DIR = Path("data")
_RECORD_FIELDS = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None)))

Stage = tuple[str, str, Path, Callable[[Path], object]]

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


def _migrate(args: argparse.Namespace) -> int:
    for name in apply_migrations(args.dsn):
        sys.stdout.write(f"applied {name}\n")
    return 0


def _load(args: argparse.Namespace) -> int:
    try:
        video_id = load_video(args.dsn, args.bundle_dir)
    except BundleError as error:
        sys.stderr.write(f"clipcite: rejected {args.bundle_dir}: {error}\n")
        return 1
    sys.stdout.write(f"loaded video {video_id} from {args.bundle_dir}\n")
    return 0


_EMBED_REFUSALS = (PrivateCorpusError, CorpusNotFoundError, ProviderError, ProviderUnavailableError)


def _embed(args: argparse.Namespace) -> int:
    try:
        count = embed_corpus(args.dsn, args.corpus, args.embedder)
    except _EMBED_REFUSALS as error:
        sys.stderr.write(f"clipcite: embedding refused: {error}\n")
        return 1
    # A provider's error message can carry the texts sent; the record keeps the type only.
    except OSError as error:
        log.error("stage_failed", extra={"stage": "embed", "error": type(error).__name__})
        return 1
    sys.stdout.write(f"embedded {count} moments of corpus {args.corpus} with {args.embedder}\n")
    return 0


def _corpus_check(args: argparse.Namespace) -> int:
    problems = check_manifest(args.manifest)
    for problem in problems:
        sys.stderr.write(f"clipcite: {problem}\n")
    if problems:
        return 1
    sys.stdout.write(f"{args.manifest}: every entry passes the license gate\n")
    return 0


def _export(args: argparse.Namespace) -> int:
    try:
        export_corpus(args.dsn, args.corpus, args.out)
    except (PrivateCorpusError, CorpusNotFoundError, NotImplementedError) as error:
        sys.stderr.write(f"clipcite: export refused: {error}\n")
        return 1
    sys.stdout.write(f"exported corpus {args.corpus} to {args.out}\n")
    return 0


def _prepare(media: Path, corpus: str) -> tuple[Path, str] | int:
    """The video's working directory and fingerprint, or the exit code of a bad call."""
    # Corpus and video slugs become directories under data/.
    if not SLUG.fullmatch(corpus) or not SLUG.fullmatch(media.stem):
        sys.stderr.write(f"clipcite: corpus and video file name must match {SLUG.pattern}\n")
        return 2
    if not media.is_file():
        sys.stderr.write(f"clipcite: no such file {media}\n")
        return 2
    workdir = DATA_DIR / corpus / media.stem
    try:
        workdir.mkdir(parents=True, exist_ok=True)
        video_sha = file_sha256(media)
    except OSError as error:
        log.error("stage_failed", extra={"stage": "fingerprint", "error": type(error).__name__})
        return 1
    return workdir, video_sha


def _speech_stages(media: Path, workdir: Path, video_sha: str) -> list[Stage]:
    audio = workdir / "audio.wav"

    def build_transcript(out: Path) -> None:
        transcript = transcribe(audio)
        write_transcript(out, transcript)
        log.info("transcribed", extra={"video": video_sha[:12], "words": len(transcript.words)})

    return [
        ("audio", AUDIO_VERSION, audio, lambda out: extract_audio(media, out)),
        # The transcript is made from audio.wav, so a new audio version re-transcribes too.
        ("asr", f"{ASR_VERSION}+{AUDIO_VERSION}", workdir / "transcript.json", build_transcript),
    ]


def _run_stages(video_sha: str, stages: Sequence[Stage]) -> int:
    for stage, stage_version, out, build in stages:
        if not _timed_stage(video_sha, stage, stage_version, out, build):
            return 1
    return 0


def _ingest_asr(args: argparse.Namespace) -> int:
    prepared = _prepare(args.video, args.corpus)
    if isinstance(prepared, int):
        return prepared
    workdir, video_sha = prepared
    return _run_stages(video_sha, _speech_stages(args.video, workdir, video_sha))


def _source_digest(*modules: ModuleType) -> str:
    """The boundary, moment and bundle rules, and the duration and slide assembly in this module,
    have no version number of their own: any change to their source makes a new stage version."""
    digest = hashlib.sha256()
    for module in modules:
        digest.update(inspect.getsource(module).encode("utf-8"))
    return digest.hexdigest()[:16]


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _slide_intervals(workdir: Path) -> tuple[list[float], list[tuple[float, float]], float]:
    """Frame times, slide intervals and duration of the video. The duration is the longer of
    the audio and the sampled screen, so every word and every interval fits in it."""
    screen = _read_json(workdir / "screen.json")
    times: list[float] = screen["times"]
    with wave.open(str(workdir / "audio.wav")) as wav:
        duration_s = max(wav.getnframes() / wav.getframerate(), times[-1])
    found = boundaries.detect_boundaries(screen["distances"], FPS)
    return times, boundaries.intervals_from_boundaries(found, duration_s), duration_s


def _slide_stages(media: Path, workdir: Path) -> list[Stage]:
    def build_screen(out: Path) -> None:
        times, distances = scan_screen(media)
        _write_json(out, {"times": times, "distances": distances})

    def build_keyframes(out: Path) -> None:
        # The old bundle points at the keyframes about to be replaced; without video.json it is
        # no bundle until the bundle stage writes the new one.
        (workdir / "video.json").unlink(missing_ok=True)
        times, intervals, _ = _slide_intervals(workdir)
        save_keyframes(media, keyframe_numbers(times, intervals), out.parent)

    def build_ocr(out: Path) -> None:
        _, intervals, _ = _slide_intervals(workdir)
        texts = []
        for idx in range(len(intervals)):
            with Image.open(workdir / keyframe_path(idx)) as image:
                texts.append(ocr_slide(image, OCR_LANG))
        _write_json(out, texts)

    keyframes_version = f"{KEYFRAMES_VERSION}+{SCREEN_VERSION}+{_source_digest(boundaries)}"
    return [
        ("screen", SCREEN_VERSION, workdir / "screen.json", build_screen),
        ("keyframes", keyframes_version, workdir / "keyframes", build_keyframes),
        (
            "ocr",
            f"{ocr_version(OCR_LANG)}+{keyframes_version}",
            workdir / "ocr.json",
            build_ocr,
        ),
    ]


def _video_meta(args: argparse.Namespace, video_sha: str, duration_s: float) -> VideoMeta:
    return VideoMeta(
        slug=args.video.stem,
        corpus=args.corpus,
        visibility=args.visibility,
        title=args.title,
        source_url=args.source_url,
        license=args.license,
        attribution=args.attribution,
        duration_s=duration_s,
        content_sha256=video_sha,
    )


def _bundle_stage(args: argparse.Namespace, workdir: Path, video_sha: str, after: str) -> Stage:
    """The bundle is remade when an earlier stage, a rule or the metadata on the command line
    changes; `after` is the version of every stage it reads."""

    def build_bundle(out: Path) -> None:
        times, intervals, duration_s = _slide_intervals(workdir)
        transcript = _read_json(workdir / "transcript.json")
        words = [Word(**word) for word in transcript["words"]]
        segments = [Segment(**segment) for segment in transcript["segments"]]
        texts: list[str] = _read_json(workdir / "ocr.json")
        slides = [
            BundleSlide(idx, keyframe_path(idx), texts[idx], (interval,))
            for idx, interval in enumerate(intervals)
        ]
        found = moments.build_moments(words, segments, intervals)
        write_bundle(
            out.parent, _video_meta(args, video_sha, duration_s), slides, found, args.course
        )
        # A bundle the loader would refuse (a transcript of instant words only gives a moment
        # with no duration) fails here, where the stage reports it, not at load time.
        read_bundle(out.parent)

    meta = [
        args.course,
        args.title,
        args.visibility,
        args.source_url,
        args.license,
        args.attribution,
    ]
    meta_digest = hashlib.sha256(json.dumps(meta).encode("utf-8")).hexdigest()[:16]
    rules = _source_digest(moments, bundle_writer, sys.modules[__name__])
    return ("bundle", f"{rules}:{meta_digest}+{after}", workdir / "video.json", build_bundle)


def _ingest_all(args: argparse.Namespace) -> int:
    prepared = _prepare(args.video, args.corpus)
    if isinstance(prepared, int):
        return prepared
    workdir, video_sha = prepared
    try:
        stages = _speech_stages(args.video, workdir, video_sha) + _slide_stages(args.video, workdir)
        after = "+".join(stage_version for _, stage_version, _, _ in stages)
        stages.append(_bundle_stage(args, workdir, video_sha, after))
    # Stage versions read the OCR engine's version and the source of the rule modules.
    except (OSError, RuntimeError) as error:
        log.error("stage_failed", extra={"stage": "versions", "error": type(error).__name__})
        return 1
    return _run_stages(video_sha, stages)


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
    print_version = commands.add_parser("version", help="print the installed clipcite version")
    print_version.set_defaults(run=_print_version)
    db_commands = commands.add_parser("db", help="manage the database").add_subparsers(
        dest="db_command", required=True
    )
    migrate = db_commands.add_parser("migrate", help="apply pending migrations")
    migrate.set_defaults(run=_migrate, db=True)
    index_commands = commands.add_parser("index", help="manage the index").add_subparsers(
        dest="index_command", required=True
    )
    load = index_commands.add_parser("load", help="load a video bundle, replacing earlier loads")
    load.add_argument("bundle_dir", type=Path, help="directory with video.json, slides.json, ...")
    load.set_defaults(run=_load, db=True)
    embed = index_commands.add_parser("embed", help="embed the moments of a corpus")
    embed.add_argument("--corpus", required=True, help="corpus slug; its row gives the visibility")
    embed.add_argument("--embedder", required=True, help="adapter module under clipcite.providers")
    embed.set_defaults(run=_embed, db=True)
    export = commands.add_parser("export", help="dump a public corpus for the hosted database")
    export.add_argument("--corpus", required=True, help="corpus slug; a private one is refused")
    export.add_argument("--out", required=True, type=Path, help="file to write")
    export.set_defaults(run=_export, db=True)
    corpus_commands = commands.add_parser("corpus", help="check corpus manifests").add_subparsers(
        dest="corpus_command", required=True
    )
    corpus_check = corpus_commands.add_parser("check", help="run the license gate on a manifest")
    corpus_check.add_argument("manifest", type=Path, help="path to a corpus manifest")
    corpus_check.set_defaults(run=_corpus_check)
    ingest_commands = commands.add_parser("ingest", help="run indexing stages").add_subparsers(
        dest="ingest_command", required=True
    )
    asr = ingest_commands.add_parser("asr", help="transcribe a video to data/<corpus>/<video>/")
    asr.add_argument("video", type=Path, help="media file; its name without extension is the slug")
    asr.add_argument("--corpus", required=True, help="corpus slug")
    asr.set_defaults(run=_ingest_asr)
    everything = ingest_commands.add_parser(
        "all", help="run every stage and write the bundle to data/<corpus>/<video>/"
    )
    everything.add_argument(
        "video", type=Path, help="media file; its name without extension is the slug"
    )
    everything.add_argument("--corpus", required=True, help="corpus slug")
    everything.add_argument("--course", required=True, help="course title, for context headers")
    everything.add_argument("--title", required=True, help="title of this lecture")
    everything.add_argument("--visibility", required=True, choices=VISIBILITIES)
    everything.add_argument("--source-url", help="public page of the video")
    everything.add_argument("--license", help="license identifier, such as CC-BY-4.0")
    everything.add_argument("--attribution", help="attribution the license asks for")
    everything.set_defaults(run=_ingest_all)
    parser.set_defaults(db=False)
    args = parser.parse_args(argv)
    if args.db:
        args.dsn = os.environ.get("CLIPCITE_DSN")
        if not args.dsn:
            sys.stderr.write("clipcite: CLIPCITE_DSN is not set; export it from .env\n")
            return 2
    result: int = args.run(args)
    return result

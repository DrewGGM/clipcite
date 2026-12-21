"""Load one video bundle into the index, replacing any earlier load of the same video."""

from pathlib import Path

import psycopg

from clipcite.index.bundle import Bundle, BundleError, read_bundle


def load_video(dsn: str, bundle_dir: Path) -> int:
    """Load the bundle in one transaction and return the video id.

    The bundle is read and checked in full before connecting. A video is identified by its
    corpus and content hash: loading it again keeps the id and replaces its slides, intervals
    and moments, so a failed reload leaves the previous load untouched. A corpus is created on
    its first video with the visibility that video declares, and never changes it afterwards.
    Each slide's keyframe_key is `<corpus>/<video slug>/<keyframe path in the bundle>`.
    """
    bundle = read_bundle(bundle_dir)
    with psycopg.connect(dsn, autocommit=True) as conn, conn.transaction():
        return load_bundle(conn, bundle)


def load_bundle(conn: psycopg.Connection, bundle: Bundle) -> int:
    """`load_video` of a bundle already read, inside the caller's transaction."""
    corpus_id = _corpus_id(conn, bundle)
    video_id = _upsert_video(conn, corpus_id, bundle)
    _delete_contents(conn, video_id)
    _insert_contents(conn, video_id, bundle)
    return video_id


def _corpus_id(conn: psycopg.Connection, bundle: Bundle) -> int:
    video = bundle.video
    # The bundle names no corpus title, so the slug stands in for it.
    conn.execute(
        "INSERT INTO corpus (slug, visibility, title) VALUES (%s, %s, %s)"
        " ON CONFLICT (slug) DO NOTHING",
        (video.corpus, video.visibility, video.corpus),
    )
    [(corpus_id, visibility)] = conn.execute(
        "SELECT id, visibility FROM corpus WHERE slug = %s", (video.corpus,)
    ).fetchall()
    if visibility != video.visibility:
        raise BundleError(
            f"video.json.visibility: corpus {video.corpus} is {visibility} in the index,"
            f" the bundle says {video.visibility}"
        )
    return int(corpus_id)


def _upsert_video(conn: psycopg.Connection, corpus_id: int, bundle: Bundle) -> int:
    video = bundle.video
    [(video_id,)] = conn.execute(
        "INSERT INTO video"
        " (corpus_id, slug, source_url, license, attribution, duration_s, content_sha256)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s)"
        " ON CONFLICT (corpus_id, content_sha256) DO UPDATE SET slug = EXCLUDED.slug,"
        " source_url = EXCLUDED.source_url, license = EXCLUDED.license,"
        " attribution = EXCLUDED.attribution, duration_s = EXCLUDED.duration_s"
        " RETURNING id",
        (
            corpus_id,
            video.slug,
            video.source_url,
            video.license,
            video.attribution,
            video.duration_s,
            video.content_sha256,
        ),
    ).fetchall()
    return int(video_id)


def _delete_contents(conn: psycopg.Connection, video_id: int) -> None:
    # Children first: the schema has no ON DELETE CASCADE.
    conn.execute("DELETE FROM moment WHERE video_id = %s", (video_id,))
    conn.execute(
        "DELETE FROM slide_interval WHERE slide_id IN (SELECT id FROM slide WHERE video_id = %s)",
        (video_id,),
    )
    conn.execute("DELETE FROM slide WHERE video_id = %s", (video_id,))


def _insert_contents(conn: psycopg.Connection, video_id: int, bundle: Bundle) -> None:
    prefix = f"{bundle.video.corpus}/{bundle.video.slug}"
    slide_ids: dict[int, int] = {}
    for slide in bundle.slides:
        [(slide_ids[slide.idx],)] = conn.execute(
            "INSERT INTO slide (video_id, idx, keyframe_key, ocr_text)"
            " VALUES (%s, %s, %s, %s) RETURNING id",
            (video_id, slide.idx, f"{prefix}/{slide.keyframe}", slide.ocr_text),
        ).fetchall()
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO slide_interval (slide_id, t_start_s, t_end_s) VALUES (%s, %s, %s)",
            [
                (slide_ids[slide.idx], start, end)
                for slide in bundle.slides
                for start, end in slide.intervals
            ],
        )
        cur.executemany(
            "INSERT INTO moment (video_id, slide_id, t_start_s, t_end_s, text, context_header)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (
                    video_id,
                    None if m.slide_idx is None else slide_ids[m.slide_idx],
                    m.t_start_s,
                    m.t_end_s,
                    m.text,
                    m.context_header,
                )
                for m in bundle.moments
            ],
        )

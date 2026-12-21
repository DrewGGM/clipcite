"""Text embeddings of the moments of one corpus (FR-8). The corpus row decides the visibility the
provider registry checks, never the caller (ADR-0004)."""

import psycopg

from clipcite.corpus.visibility import corpus_visibility
from clipcite.providers.base import ProviderUnavailableError
from clipcite.providers.registry import get_embedder

# moment.embedding is halfvec(1024) (db/migrations/0002_moment_embedding.sql). Checked
# here as well so a wrong answer is reported as the provider's, with no text in it.
EMBEDDING_DIM = 1024

# What gets embedded is the context header plus the text (docs/architecture.md, section 6).
# The visibility is matched again where the texts are read: a corpus that stopped being the
# visibility the registry checked gives no rows.
_PENDING = """
SELECT m.id, concat_ws(E'\\n', m.context_header, m.text)
FROM moment m JOIN video v ON v.id = m.video_id JOIN corpus c ON c.id = v.corpus_id
WHERE c.slug = %s AND c.visibility = %s AND m.embedding_model IS DISTINCT FROM %s
ORDER BY m.id
"""
_STORE = "UPDATE moment SET embedding = %s::halfvec, embedding_model = %s WHERE id = %s"


def embed_corpus(dsn: str, slug: str, embedder_name: str, batch: int = 64) -> int:
    """Embed the moments whose stored model is not this embedder's and return how many.

    Each batch is stored in its own transaction, so an interrupted run keeps what it finished
    and the next run picks up the rest.
    """
    # A batch below 1 would loop zero times and still report every moment as embedded.
    if batch < 1:
        raise ValueError(f"batch must be at least 1, not {batch}")
    visibility = corpus_visibility(dsn, slug)
    embedder = get_embedder(embedder_name, visibility)
    with psycopg.connect(dsn, autocommit=True) as conn:
        pending = conn.execute(_PENDING, (slug, visibility, embedder.model)).fetchall()
        for start in range(0, len(pending), batch):
            rows = pending[start : start + batch]
            vectors = embedder.embed([text for _, text in rows], "document")
            if len(vectors) != len(rows) or any(len(v) != EMBEDDING_DIM for v in vectors):
                raise ProviderUnavailableError(
                    f"{embedder_name} did not return {len(rows)} vectors of {EMBEDDING_DIM}"
                )
            with conn.transaction(), conn.cursor() as cur:
                cur.executemany(
                    _STORE,
                    [
                        (_halfvec(vector), embedder.model, moment_id)
                        for (moment_id, _), vector in zip(rows, vectors, strict=True)
                    ],
                )
    return len(pending)


def _halfvec(vector: list[float]) -> str:
    """pgvector's text form; a non-finite value fails the cast in the database."""
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"

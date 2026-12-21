"""Corpus visibility, the fact every boundary of ADR-0004 decides on."""

from typing import Literal

import psycopg

type Visibility = Literal["public", "private"]


class PrivateCorpusError(Exception):
    """Something that may only touch a public corpus was asked to touch a private one."""


class CorpusNotFoundError(LookupError):
    """No corpus has that slug."""


def corpus_visibility(dsn: str, slug: str) -> Visibility:
    """The visibility stored in the corpus row; only an exact `public` reads as public."""
    with psycopg.connect(dsn) as conn:
        row = conn.execute("SELECT visibility FROM corpus WHERE slug = %s", (slug,)).fetchone()
    if row is None:
        raise CorpusNotFoundError(f"no corpus {slug!r}")
    return "public" if row[0] == "public" else "private"

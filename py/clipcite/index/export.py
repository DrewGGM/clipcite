"""Export of a corpus index toward the hosted database (ADR-0004: public corpora only)."""

from pathlib import Path

from clipcite.corpus.visibility import PrivateCorpusError, corpus_visibility


def export_corpus(dsn: str, slug: str, out: Path) -> None:
    """Dumps the index of a public corpus to `out`; a private corpus is refused before any write.

    The dump itself is T-026's (docs/plan/tasks.md); until then a public corpus is refused too.
    """
    if corpus_visibility(dsn, slug) != "public":
        raise PrivateCorpusError(f"corpus {slug!r} is private and never leaves this machine")
    raise NotImplementedError(f"the dump of public corpus {slug!r} to {out} arrives with T-026")

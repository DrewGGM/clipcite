"""search_moments over a fixture whose order is known by construction: lexical ranks come from how
often the query terms appear, dense ranks from hand-written cosines against the query vector.
m4, first only in the dense leg, is inserted before m1, first only in the lexical one, so their
tie in the fused score is decided by moment id and not by the order of the join."""

import json
import math
from pathlib import Path
from typing import Any

import psycopg
import pytest

pytestmark = pytest.mark.integration

FIXTURE = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "search" / "moments.json").read_text(
        encoding="utf-8"
    )
)
ALL_LEGS = (True, True, False)


def _halfvec(head: list[float] | None) -> str | None:
    """The fixture writes the first dimensions by hand; the rest of the 1,024 are zero."""
    if head is None:
        return None
    return "[" + ",".join(str(x) for x in head + [0.0] * (1024 - len(head))) + "]"


def _insert(conn: psycopg.Connection, corpus: str, moments: list[dict[str, Any]]) -> None:
    [(corpus_id,)] = conn.execute(
        "INSERT INTO corpus (slug, visibility, title) VALUES (%s, 'public', %s) RETURNING id",
        (corpus, corpus),
    ).fetchall()
    videos: dict[str, int] = {}
    for moment in moments:
        if moment["video"] not in videos:
            [(videos[moment["video"]],)] = conn.execute(
                "INSERT INTO video (corpus_id, slug, duration_s, content_sha256)"
                " VALUES (%s, %s, 600, %s) RETURNING id",
                (corpus_id, moment["video"], f"{corpus}-{moment['video']}"),
            ).fetchall()
        vector = _halfvec(moment["vector"])
        conn.execute(
            "INSERT INTO moment (video_id, t_start_s, t_end_s, text, embedding, embedding_model)"
            " VALUES (%s, 0, 30, %s, %s::halfvec, %s)",
            (videos[moment["video"]], moment["text"], vector, vector and "hand:v1"),
        )


@pytest.fixture
def search_dsn(index_dsn: str) -> str:
    with psycopg.connect(index_dsn) as conn:
        _insert(conn, "search", FIXTURE["moments"])
        _insert(conn, "otro", [FIXTURE["other_corpus"]])
    return index_dsn


def _keys(dsn: str) -> dict[int, str]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute("SELECT id, text FROM moment").fetchall()
    by_text = {m["text"]: m["key"] for m in [*FIXTURE["moments"], FIXTURE["other_corpus"]]}
    return {moment_id: by_text[text] for moment_id, text in rows}


def _video_id(dsn: str, slug: str) -> int:
    with psycopg.connect(dsn) as conn:
        [(video_id,)] = conn.execute("SELECT id FROM video WHERE slug = %s", (slug,)).fetchall()
    return int(video_id)


def _search(
    dsn: str,
    legs: tuple[bool, bool, bool] = ALL_LEGS,
    *,
    corpus: str = "search",
    query: str = FIXTURE["query"],
    qvec: str | None = _halfvec(FIXTURE["query_vector"]),
    k: int = 20,
    video_id: int | None = None,
) -> list[tuple[str, float, int | None, int | None, int | None]]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT * FROM search_moments(%s, %s, %s::halfvec, %s, %s, %s, %s, %s)",
            (corpus, query, qvec, k, *legs, video_id),
        ).fetchall()
    keys = _keys(dsn)
    return [
        (keys[moment_id], score, lex, dense, slide) for moment_id, score, lex, dense, slide in rows
    ]


def _order(rows: list[tuple[str, float, int | None, int | None, int | None]]) -> list[str]:
    return [key for key, *_ in rows]


def test_the_lexical_leg_alone_ranks_by_how_often_the_query_terms_appear(search_dsn: str) -> None:
    rows = _search(search_dsn, (True, False, False))
    assert _order(rows) == ["m1", "m2", "m3"]
    assert [(lex, dense) for _, _, lex, dense, _ in rows] == [(1, None), (2, None), (3, None)]


def test_the_dense_leg_alone_ranks_by_cosine_and_skips_moments_without_a_vector(
    search_dsn: str,
) -> None:
    rows = _search(search_dsn, (False, True, False))
    assert _order(rows) == ["m4", "m2", "m5", "m6", "m7", "m8", "m9", "m10", "m11", "m3"]
    assert [dense for *_, dense, _ in rows] == list(range(1, 11))
    assert all(lex is None for _, _, lex, _, _ in rows)


def test_fusion_puts_second_in_both_legs_ahead_of_first_in_only_one(search_dsn: str) -> None:
    rows = _search(search_dsn)
    order = _order(rows)
    assert order == ["m2", "m3", "m4", "m1", "m5", "m6", "m7", "m8", "m9", "m10", "m11"]
    assert order.index("m2") < order.index("m1")
    for _, score, lex, dense, slide in rows:
        expected = sum(1 / (60 + rank) for rank in (lex, dense) if rank is not None)
        assert math.isclose(score, expected)
        assert slide is None


def test_equal_scores_are_ordered_by_moment_id_and_the_order_is_stable(search_dsn: str) -> None:
    first = _search(search_dsn)
    # m4 is first only in the dense leg and m1 only in the lexical one: same score.
    assert first[2][1] == first[3][1]
    ids = {key: moment_id for moment_id, key in _keys(search_dsn).items()}
    assert [key for key, *_ in first[2:4]] == ["m4", "m1"]
    assert ids["m4"] < ids["m1"]
    assert _search(search_dsn) == first


def test_k_caps_the_number_of_rows(search_dsn: str) -> None:
    assert _order(_search(search_dsn, k=3)) == ["m2", "m3", "m4"]


def test_a_video_filter_keeps_only_that_video_and_ranks_within_it(search_dsn: str) -> None:
    rows = _search(search_dsn, video_id=_video_id(search_dsn, "v2"))
    assert rows == [("m11", 1 / 61, None, 1, None)]


def test_another_corpus_gets_none_of_these_moments(search_dsn: str) -> None:
    assert _search(search_dsn, corpus="otro", video_id=_video_id(search_dsn, "v1")) == []
    assert _search(search_dsn, corpus="nadie") == []
    assert _order(_search(search_dsn, corpus="otro")) == ["x1"]


def test_with_both_legs_off_there_are_no_rows(search_dsn: str) -> None:
    assert _search(search_dsn, (False, False, False)) == []
    assert _search(search_dsn, (False, False, True)) == []


def test_a_null_query_vector_turns_the_dense_leg_off(search_dsn: str) -> None:
    lexical_only = _search(search_dsn, (True, False, False))
    assert _search(search_dsn, qvec=None) == lexical_only
    assert _search(search_dsn, (False, True, False), qvec=None) == []


def test_the_slide_text_flag_changes_nothing_until_its_leg_exists(search_dsn: str) -> None:
    assert _search(search_dsn, (True, True, True)) == _search(search_dsn)


def test_a_moment_with_any_of_the_query_terms_is_found(search_dsn: str) -> None:
    # A question in a student's words rarely has all its terms in one moment (T-015 pilot).
    question = "¿Qué clave primaria sirve en fotosíntesis?"
    rows = _search(search_dsn, (True, False, False), query=question)
    assert _order(rows) == ["m1", "m2", "m3"]


def test_a_moment_with_more_of_the_terms_ranks_first(index_dsn: str) -> None:
    texts = ["clave", "clave clave clave clave clave clave clave clave", "clave primaria"]
    moments = [{"key": text, "video": "v1", "text": text, "vector": None} for text in texts]
    with psycopg.connect(index_dsn) as conn:
        _insert(conn, "search", moments)
    assert _lexical_texts(index_dsn, "clave primaria") == [texts[2], texts[1], texts[0]]


@pytest.mark.parametrize("url", ["http://x.com/p!q&r|s", "http://x.com/a:b", "http://x.com/a'b\\c"])
def test_a_lexeme_with_tsquery_operators_is_matched_literally(index_dsn: str, url: str) -> None:
    moments = [
        {"key": "url", "video": "v1", "text": f"la guía está en {url}", "vector": None},
        {"key": "otro", "video": "v1", "text": "la guía está en papel", "vector": None},
    ]
    with psycopg.connect(index_dsn) as conn:
        _insert(conn, "search", moments)
    assert _lexical_texts(index_dsn, url) == [moments[0]["text"]]


def _lexical_texts(dsn: str, query: str) -> list[str]:
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT m.text FROM search_moments('search', %s, NULL, 10, true, false, false) s"
            " JOIN moment m ON m.id = s.moment_id ORDER BY s.rrf_score DESC, s.moment_id",
            (query,),
        ).fetchall()
    return [text for (text,) in rows]


def test_a_query_of_stop_words_only_finds_nothing(search_dsn: str) -> None:
    assert _search(search_dsn, (True, False, False), query="¿de qué y para qué?") == []
    assert _search(search_dsn, (True, False, False), query="") == []


def test_the_query_is_parsed_into_lexemes_never_spliced_into_sql(
    search_dsn: str,
) -> None:
    with psycopg.connect(search_dsn) as conn:
        [(source, language)] = conn.execute(
            "SELECT p.prosrc, l.lanname FROM pg_proc p JOIN pg_language l ON l.oid = p.prolang"
            " WHERE p.proname = 'search_moments'"
        ).fetchall()
    # A plain SQL function cannot build and run a statement, and the query text is used once.
    assert language == "sql"
    assert source.count("p_query") == source.count("to_tsvector('spanish', p_query)") == 1
    hostile = 'clave\'); DROP TABLE moment; -- "primaria" OR -'
    _search(search_dsn, (True, False, False), query=hostile)
    with psycopg.connect(search_dsn) as conn:
        [(count,)] = conn.execute("SELECT count(*) FROM moment").fetchall()
    assert count == len(FIXTURE["moments"]) + 1


def _fill_crowded(conn: psycopg.Connection) -> None:
    """55 moments that all match the query. Ten share the best vector (c0 to c9), 35 follow with
    falling cosines, and ten more share one vector (c45 to c54) across the cut at rank 50. The
    lower half of each tied group is rewritten, so it sits after the rest on disk."""
    vectors = [[1.0, 0.0]] * 10
    vectors += [[1 - i / 100, (1 - (1 - i / 100) ** 2) ** 0.5] for i in range(1, 36)]
    vectors += [[0.5, 0.866]] * 10
    moments = [
        {"key": f"c{i}", "video": "c", "text": f"clave primaria {i}", "vector": vector}
        for i, vector in enumerate(vectors)
    ]
    _insert(conn, "lleno", moments)
    for i in [*range(5), *range(45, 50)]:
        conn.execute(
            "UPDATE moment SET context_header = '' WHERE text = %s", (f"clave primaria {i}",)
        )


@pytest.fixture
def crowded_dsn(index_dsn: str) -> str:
    with psycopg.connect(index_dsn) as conn:
        _fill_crowded(conn)
    return index_dsn


def _ids_by_text(dsn: str) -> dict[str, int]:
    with psycopg.connect(dsn) as conn:
        return dict(conn.execute("SELECT text, id FROM moment").fetchall())


def test_each_leg_ranks_at_most_50_and_breaks_its_ties_by_moment_id(crowded_dsn: str) -> None:
    ids = _ids_by_text(crowded_dsn)
    qvec = _halfvec(FIXTURE["query_vector"])
    with psycopg.connect(crowded_dsn) as conn:
        rows = conn.execute(
            "SELECT moment_id, lex_rank, dense_rank"
            " FROM search_moments('lleno', 'clave primaria', %s::halfvec, 200, true, true, false)",
            (qvec,),
        ).fetchall()
    by_id = {moment_id: (lex, dense) for moment_id, lex, dense in rows}
    first_fifty = sorted(ids.values())[:50]
    assert sorted(by_id) == first_fifty
    # Every moment has the same lexical score, so the lexical ranks follow the ids.
    assert [by_id[moment_id][0] for moment_id in first_fifty] == list(range(1, 51))
    # Tied moments rank by id although the lower ids are stored last, and at the cut the
    # lower ids are the ones kept.
    dense = {i: by_id.get(ids[f"clave primaria {i}"], (None, None))[1] for i in range(55)}
    assert [dense[i] for i in range(10)] == list(range(1, 11))
    assert [dense[i] for i in range(45, 55)] == [46, 47, 48, 49, 50] + [None] * 5
    assert max(dense for _, dense in by_id.values()) == 50

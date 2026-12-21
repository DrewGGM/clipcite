-- The lexical leg of search_moments matches a moment that holds any term of the question, not
-- all of them. With websearch_to_tsquery every term had to be in one moment, and 26 of the 27
-- answerable questions of the T-015 pilot drafts found no moment at all; ts_rank still puts
-- the moments that hold more of the terms, and more often, first. The rest of the function is
-- that of 0003_search_moments.sql. The runner wraps this file in one transaction.

CREATE OR REPLACE FUNCTION search_moments(
    p_corpus text,
    p_query text,
    p_qvec halfvec(1024),
    p_k int,
    p_use_lexical boolean,
    p_use_dense boolean,
    p_use_slide_text boolean,
    p_video_id bigint DEFAULT NULL
)
RETURNS TABLE (
    moment_id bigint,
    rrf_score double precision,
    lex_rank int,
    dense_rank int,
    slide_rank int
)
LANGUAGE sql STABLE
AS $$
    -- Not materialized: each leg reads only the column it needs.
    WITH scope AS NOT MATERIALIZED (
        SELECT m.id, m.tsv, m.embedding
        FROM moment m
        JOIN video v ON v.id = m.video_id
        JOIN corpus c ON c.id = v.corpus_id
        WHERE c.slug = p_corpus AND (p_video_id IS NULL OR m.video_id = p_video_id)
    ),
    lexical AS (
        SELECT id, row_number() OVER (ORDER BY score DESC, id)::int AS rank
        FROM (
            SELECT s.id, ts_rank(s.tsv, q.query) AS score
            FROM scope s, (
                -- Every lexeme of the question, joined by OR. Each one is already stemmed and
                -- goes between quotes with its quotes doubled and its backslashes escaped, as
                -- the tsquery parser reads them, so no operator of the question reaches it.
                -- Without lexemes the query is NULL and matches nothing.
                SELECT string_agg(
                    '''' || replace(replace(lexeme, '\', '\\'), '''', '''''') || '''', ' | '
                )::tsquery
                FROM unnest(tsvector_to_array(to_tsvector('spanish', p_query))) AS lexeme
            ) AS q (query)
            WHERE p_use_lexical AND s.tsv @@ q.query
            ORDER BY score DESC, s.id
            LIMIT 50
        ) AS top
    ),
    dense AS (
        SELECT id, row_number() OVER (ORDER BY distance, id)::int AS rank
        FROM (
            SELECT s.id, s.embedding <=> p_qvec AS distance
            FROM scope s
            WHERE p_use_dense AND p_qvec IS NOT NULL AND s.embedding IS NOT NULL
            ORDER BY distance, s.id
            LIMIT 50
        ) AS top
    )
    SELECT
        coalesce(l.id, d.id),
        coalesce(1.0::float8 / (60 + l.rank), 0) + coalesce(1.0::float8 / (60 + d.rank), 0),
        l.rank,
        d.rank,
        NULL::int
    FROM lexical l
    FULL JOIN dense d ON d.id = l.id
    ORDER BY 2 DESC, 1
    LIMIT p_k
$$;

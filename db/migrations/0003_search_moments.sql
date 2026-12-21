-- search_moments: the one implementation of hybrid retrieval (ADR-0002, docs/architecture.md,
-- section 6). The service and the lab call it; neither rebuilds a leg or the fusion.
-- The runner wraps this file in one transaction; it must not issue BEGIN or COMMIT itself.
--
-- Each leg ranks at most 50 moments of the corpus (and of p_video_id when given); Reciprocal
-- Rank Fusion with k = 60 adds 1 / (60 + rank) over the legs a moment appears in. Ties in a leg
-- and in the fused score go to the lower moment id, so the order is the same on every run.
-- p_use_slide_text is accepted and does nothing until the slide text leg exists (T-031).
-- The function argument's typmod is not enforced by PostgreSQL: a query vector of another
-- dimension fails in the distance operator.

CREATE FUNCTION search_moments(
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
            FROM scope s, websearch_to_tsquery('spanish', p_query) AS q (query)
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

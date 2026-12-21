-- Text embedding of each moment (ADR-0002): a half-precision vector of 1,024 dimensions and the
-- adapter and model that made it. The index and the queries of a corpus use the same one.
-- The runner wraps this file in one transaction; it must not issue BEGIN or COMMIT itself.

CREATE EXTENSION IF NOT EXISTS vector;

-- ADR-0002 asks to check the pgvector version when migrating: halfvec arrived in 0.7.0.
DO $$
DECLARE
    found text := (SELECT extversion FROM pg_extension WHERE extname = 'vector');
BEGIN
    IF string_to_array(found, '.')::int[] < ARRAY[0, 7, 0] THEN
        RAISE EXCEPTION 'pgvector % is too old: halfvec needs 0.7.0 or later', found;
    END IF;
END
$$;

ALTER TABLE moment
    ADD COLUMN embedding halfvec(1024),
    ADD COLUMN embedding_model text,
    -- A vector without the model that made it cannot be matched to its queries.
    ADD CONSTRAINT moment_embedding_has_model
        CHECK ((embedding IS NULL) = (embedding_model IS NULL));

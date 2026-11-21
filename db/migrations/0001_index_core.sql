-- Index core (docs/architecture.md, data model): corpus, video, slide, slide_interval, moment.
-- The runner wraps this file in one transaction; it must not issue BEGIN or COMMIT itself.
-- Times are seconds from the start of the video.

CREATE TABLE corpus (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug text NOT NULL UNIQUE,
    -- The provider registry refuses hosted adapters for private corpora (ADR-0004).
    visibility text NOT NULL CHECK (visibility IN ('public', 'private')),
    title text NOT NULL
);

CREATE TABLE video (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    corpus_id bigint NOT NULL REFERENCES corpus (id),
    slug text NOT NULL,
    -- Null for private recordings, which have no public source or license.
    source_url text,
    license text,
    attribution text,
    duration_s numeric NOT NULL CHECK (duration_s > 0),
    content_sha256 text NOT NULL,
    UNIQUE (corpus_id, content_sha256)
);

CREATE TABLE slide (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    video_id bigint NOT NULL REFERENCES video (id),
    idx int NOT NULL CHECK (idx >= 0),
    keyframe_key text NOT NULL,
    ocr_text text NOT NULL,
    UNIQUE (video_id, idx)
);

CREATE TABLE slide_interval (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slide_id bigint NOT NULL REFERENCES slide (id),
    t_start_s numeric NOT NULL CHECK (t_start_s >= 0),
    t_end_s numeric NOT NULL,
    CHECK (t_end_s > t_start_s)
);

CREATE TABLE moment (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    video_id bigint NOT NULL REFERENCES video (id),
    slide_id bigint REFERENCES slide (id),
    t_start_s numeric NOT NULL CHECK (t_start_s >= 0),
    t_end_s numeric NOT NULL,
    text text NOT NULL,
    context_header text,
    -- Header plus text is what the lexical leg searches (docs/architecture.md, section 6).
    tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('spanish', coalesce(context_header, '') || ' ' || text)
    ) STORED,
    CHECK (t_end_s > t_start_s)
);

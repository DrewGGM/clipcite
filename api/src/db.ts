import postgres from "postgres";

import type { Env } from "./env";

export interface MomentHit {
  moment_id: number;
  text: string;
  // Reciprocal Rank Fusion score of search_moments.
  score: number;
  lex_rank: number | null;
  dense_rank: number | null;
  video_slug: string;
  source_url: string | null;
  t_start_s: number;
  t_end_s: number;
  slide_idx: number | null;
  keyframe_key: string | null;
  slide_text: string | null;
}

export interface SearchArgs {
  question: string;
  // Unit-length query vector of the corpus's space, or null without the dense leg.
  qvec: number[] | null;
  corpus: string;
  videoId?: number;
  k: number;
  lexical: boolean;
  dense: boolean;
}

export interface Db {
  countVideos(): Promise<number>;
  corpusExists(slug: string): Promise<boolean>;
  /** Distinct `moment.embedding_model` values of the corpus's embedded moments. */
  embeddingModels(corpus: string): Promise<string[]>;
  searchMoments(args: SearchArgs): Promise<MomentHit[]>;
}

/** A failure of the database or of the connection to it. */
export class DbError extends Error {
  constructor(cause: unknown) {
    super("Database request failed", { cause });
    this.name = "DbError";
  }
}

const options = {
  // A Worker cannot reuse a socket across requests, so each request opens its own connection.
  max: 1,
  // A suspended hosted database takes several seconds to wake (docs/architecture.md, section 8).
  connect_timeout: 10,
  // Only built-in types are read; skipping the type lookup saves a round trip per connection.
  fetch_types: false,
  // Ids and counts are bigint; they stay far below 2^53, so a JS number holds them exactly.
  types: {
    bigint: { to: 20, from: [20], serialize: (n: number) => String(n), parse: Number },
  },
};

type Sql = postgres.Sql<{ bigint: number }>;

/** Runs `run` on a fresh connection and closes it; `run` must only issue queries. */
export async function withDb<T>(env: Env, run: (db: Db) => Promise<T>): Promise<T> {
  const sql = postgres(env.CLIPCITE_DSN, options);
  try {
    return await run(queries(sql));
  } catch (error) {
    throw new DbError(error);
  } finally {
    await sql.end();
  }
}

function queries(sql: Sql): Db {
  return {
    async countVideos() {
      const [row] = await sql<[{ n: number }]>`SELECT count(*) AS n FROM video`;
      return row.n;
    },
    async corpusExists(slug) {
      const rows = await sql`SELECT 1 FROM corpus WHERE slug = ${slug}`;
      return rows.length > 0;
    },
    async embeddingModels(corpus) {
      const rows = await sql<{ model: string }[]>`
        SELECT DISTINCT m.embedding_model AS model
        FROM moment AS m
             JOIN video AS v ON v.id = m.video_id
             JOIN corpus AS c ON c.id = v.corpus_id
        WHERE c.slug = ${corpus} AND m.embedding_model IS NOT NULL
        ORDER BY 1`;
      return rows.map((row) => row.model);
    },
    searchMoments({ question, qvec, corpus, videoId, k, lexical, dense }) {
      // The one implementation of retrieval (ADR-0002); this only adds what a citation shows.
      const vector = qvec === null ? null : `[${qvec.join(",")}]`;
      return sql<MomentHit[]>`
        SELECT s.moment_id, s.rrf_score AS score, s.lex_rank, s.dense_rank, m.text,
               v.slug AS video_slug, v.source_url,
               m.t_start_s::float8 AS t_start_s, m.t_end_s::float8 AS t_end_s,
               sl.idx AS slide_idx, sl.keyframe_key, sl.ocr_text AS slide_text
        FROM search_moments(${corpus}, ${question}, ${vector}::halfvec(1024), ${k}::int,
                            ${lexical}::boolean, ${dense}::boolean, false,
                            ${videoId ?? null}::bigint) AS s
             JOIN moment AS m ON m.id = s.moment_id
             JOIN video AS v ON v.id = m.video_id
             LEFT JOIN slide AS sl ON sl.id = m.slide_id
        ORDER BY s.rrf_score DESC, s.moment_id`;
    },
  };
}

import postgres from "postgres";

import type { Env } from "./env";

export interface LexicalHit {
  moment_id: number;
  text: string;
  score: number;
  video_slug: string;
  source_url: string | null;
  t_start_s: number;
  t_end_s: number;
  slide_idx: number | null;
  keyframe_key: string | null;
  slide_text: string | null;
}

export interface LexicalScope {
  corpus: string;
  videoId?: number;
}

export interface Db {
  countVideos(): Promise<number>;
  corpusExists(slug: string): Promise<boolean>;
  searchLexical(question: string, scope: LexicalScope, limit: number): Promise<LexicalHit[]>;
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
    searchLexical(question, scope, limit) {
      // Full text over moment.tsv until search_moments (T-018) replaces this query.
      return sql<LexicalHit[]>`
        SELECT m.id AS moment_id, m.text, ts_rank(m.tsv, query) AS score,
               v.slug AS video_slug, v.source_url,
               m.t_start_s::float8 AS t_start_s, m.t_end_s::float8 AS t_end_s,
               s.idx AS slide_idx, s.keyframe_key, s.ocr_text AS slide_text
        FROM websearch_to_tsquery('spanish', ${question}) AS query,
             moment AS m
             JOIN video AS v ON v.id = m.video_id
             JOIN corpus AS c ON c.id = v.corpus_id
             LEFT JOIN slide AS s ON s.id = m.slide_id
        WHERE c.slug = ${scope.corpus}
          AND m.tsv @@ query
          AND (${scope.videoId ?? null}::bigint IS NULL OR v.id = ${scope.videoId ?? null})
        ORDER BY score DESC, m.id
        LIMIT ${limit}`;
    },
  };
}

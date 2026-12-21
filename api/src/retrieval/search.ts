import type { Db, MomentHit } from "../db";
import type { Embedder } from "../providers/embedder";
import type { Pipeline } from "./pipeline";

export interface Scope {
  corpus: string;
  videoId?: number;
}

type StageStatus = "ok" | "unavailable" | "failed" | "timeout";

export interface Stage {
  name: "embed" | "search";
  ms: number;
  status: StageStatus;
}

export interface Retrieval {
  hits: MomentHit[];
  // A dense leg that could not run shows as an `embed` stage whose status is not `ok`.
  stages: Stage[];
}

// The generator will receive 8 moments (docs/architecture.md, section 4, query sequence).
const MOMENT_LIMIT = 8;
export const EMBED_TIMEOUT_MS = 3000;
// moment.embedding is halfvec(1024) (db/migrations/0002_moment_embedding.sql).
const DIMENSIONS = 1024;

/**
 * The moments for a question through `search_moments`. The question is embedded only for the
 * dense leg, by the adapter of the one vector space the corpus was embedded in; when that is
 * not possible, or the adapter fails, is slow or answers a vector it cannot use, the search
 * goes on with the lexical leg alone.
 */
export async function retrieve(
  db: Db,
  question: string,
  pipeline: Pipeline,
  scope: Scope,
  embedderFor: (space: string) => Embedder | null,
): Promise<Retrieval> {
  const stages: Stage[] = [];
  let qvec: number[] | null = null;
  if (pipeline.dense) {
    const started = Date.now();
    const embedded = await queryVector(db, question, scope.corpus, embedderFor);
    stages.push({ name: "embed", ms: Date.now() - started, status: embedded.status });
    qvec = embedded.vector;
  }
  const dense = qvec !== null;
  const started = Date.now();
  const hits = await db.searchMoments({
    question,
    qvec,
    corpus: scope.corpus,
    ...(scope.videoId === undefined ? {} : { videoId: scope.videoId }),
    k: MOMENT_LIMIT,
    lexical: pipeline.lexical || !dense,
    dense,
  });
  stages.push({ name: "search", ms: Date.now() - started, status: "ok" });
  return { hits, stages };
}

async function queryVector(
  db: Db,
  question: string,
  corpus: string,
  embedderFor: (space: string) => Embedder | null,
): Promise<{ vector: number[] | null; status: StageStatus }> {
  // A query vector only compares with moments of its own space; two spaces cannot be fused.
  const spaces = await db.embeddingModels(corpus);
  const [space] = spaces;
  const embedder = spaces.length === 1 && space !== undefined ? embedderFor(space) : null;
  if (embedder === null) {
    return { vector: null, status: "unavailable" };
  }
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<"timeout">((resolve) => {
    timer = setTimeout(() => {
      resolve("timeout");
    }, EMBED_TIMEOUT_MS);
  });
  try {
    const answer = await Promise.race([embedder.embedQuery(question), timeout]);
    if (answer === "timeout") {
      return { vector: null, status: "timeout" };
    }
    const vector = unit(answer);
    return vector === null ? { vector: null, status: "failed" } : { vector, status: "ok" };
  } catch {
    return { vector: null, status: "failed" };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * The vector scaled to length 1, or null when it cannot be used: another dimension, a
 * component that is not finite, or no direction at all (its cosine distance is NaN and would
 * rank by id only). At length 1 every component fits halfvec, and at least one is 1/32 or more,
 * so the vector does not round to zero there.
 */
function unit(vector: number[]): number[] | null {
  if (vector.length !== DIMENSIONS || !vector.every((x) => Number.isFinite(x))) {
    return null;
  }
  const norm = Math.hypot(...vector);
  return norm > 0 && Number.isFinite(norm) ? vector.map((x) => x / norm) : null;
}

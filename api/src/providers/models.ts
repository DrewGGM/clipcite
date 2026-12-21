import type { Env } from "../env";
import type { Embedder } from "./embedder";
import { fakeEmbedder } from "./fake";
import { workersAiEmbedder } from "./workersAi";

/**
 * The query models the service can run, as in py/clipcite/providers/models.toml (a test keeps
 * both in step). The local one (`local_st`) runs only on the indexing machine, so a corpus
 * embedded with it is searched without the dense leg.
 */
export const EMBEDDERS = {
  fake: { model: "shake256-v1", dimensions: 1024 },
  workers_ai: { model: "@cf/qwen/qwen3-embedding-0.6b", dimensions: 1024 },
} as const;

/** The adapter for a vector space, or null when this service cannot embed queries in it. */
export function embedderFor(space: string, env: Pick<Env, "AI">): Embedder | null {
  if (space === `fake:${EMBEDDERS.fake.model}`) {
    return fakeEmbedder(EMBEDDERS.fake.model, EMBEDDERS.fake.dimensions);
  }
  if (space === `workers_ai:${EMBEDDERS.workers_ai.model}` && env.AI !== undefined) {
    return workersAiEmbedder(env.AI, EMBEDDERS.workers_ai.model);
  }
  return null;
}

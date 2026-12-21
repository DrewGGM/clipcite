/** Which stages a query runs (docs/evaluation-plan.md, section 5). */
export interface Pipeline {
  lexical: boolean;
  dense: boolean;
  slideText: boolean;
  rerank: boolean;
  graph: boolean;
  generate: boolean;
  generator?: string;
}

/**
 * What the demo runs, and what a request runs unless it carries the evaluation credential.
 * Only the lexical leg until experiment E2 (T-027) shows that another stage earns its place.
 */
export const SERVED_PIPELINE: Readonly<Pipeline> = Object.freeze({
  lexical: true,
  dense: false,
  slideText: false,
  rerank: false,
  graph: false,
  generate: false,
});

const FLAGS = ["lexical", "dense", "slideText", "rerank", "graph", "generate"] as const;
// Stages whose task has not landed yet: refused, so no run reports a stage that did not run.
const NOT_YET = new Set<string>(["slideText", "rerank", "graph", "generate"]);

export class PipelineError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PipelineError";
  }
}

/** The pipeline of a request body; each stage it does not name keeps its served value. */
export function parsePipeline(input: unknown): Pipeline {
  if (input === undefined) {
    return { ...SERVED_PIPELINE };
  }
  if (typeof input !== "object" || input === null || Array.isArray(input)) {
    throw new PipelineError("pipeline must be an object");
  }
  const pipeline: Pipeline = { ...SERVED_PIPELINE };
  for (const [key, value] of Object.entries(input)) {
    pipeline[stageOf(key, value)] = value as boolean;
  }
  if (!pipeline.lexical && !pipeline.dense) {
    throw new PipelineError("pipeline needs the lexical or the dense leg");
  }
  return pipeline;
}

function stageOf(key: string, value: unknown): (typeof FLAGS)[number] {
  const flag = FLAGS.find((name) => name === key);
  if (flag === undefined) {
    throw new PipelineError(
      key === "generator" ? "pipeline.generator is not available yet" : `pipeline has no stage ${key}`,
    );
  }
  if (typeof value !== "boolean") {
    throw new PipelineError(`pipeline.${key} must be a boolean`);
  }
  if (value && NOT_YET.has(flag)) {
    throw new PipelineError(`pipeline stage ${key} is not available yet`);
  }
  return flag;
}

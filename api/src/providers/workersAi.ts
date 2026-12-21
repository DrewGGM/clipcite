import type { AiBinding } from "../env";
import type { Embedder } from "./embedder";

/**
 * Workers AI through the binding of the deployment. As in the Python adapter, the question
 * goes in `queries`, so the model adds its default query instruction.
 */
export function workersAiEmbedder(ai: AiBinding, model: string): Embedder {
  return {
    space: `workers_ai:${model}`,
    async embedQuery(text) {
      const answer = (await ai.run(model, { queries: [text] })) as { data?: unknown };
      const vector: unknown = Array.isArray(answer.data) ? answer.data[0] : undefined;
      if (!isNumbers(vector)) {
        throw new Error("Workers AI answered without a vector");
      }
      return vector;
    },
  };
}

function isNumbers(value: unknown): value is number[] {
  return Array.isArray(value) && value.every((x) => typeof x === "number");
}

import { Hono } from "hono";
import { bodyLimit } from "hono/body-limit";

import { withDb, type MomentHit } from "../db";
import type { AppEnv } from "../env";
import { apiError } from "../errors";
import { hasEvalToken } from "../evalToken";
import { embedderFor } from "../providers/models";
import { PipelineError, SERVED_PIPELINE, parsePipeline, type Pipeline } from "../retrieval/pipeline";
import { retrieve, type Scope, type Stage } from "../retrieval/search";

export interface Citation {
  moment_id: number;
  video_slug: string;
  source_url: string | null;
  t_start_s: number;
  t_end_s: number;
  slide_idx: number | null;
  keyframe_key: string | null;
  // Alt text of the thumbnail in the web (docs/testing-strategy.md, section 7).
  slide_text: string | null;
  deep_link: string | null;
}

interface Moment {
  moment_id: number;
  text: string;
  score: number;
}

interface AskRequest {
  question: string;
  scope: Scope;
  pipeline: unknown;
}

interface Invalid {
  field: string;
  message: string;
}

const MAX_QUESTION_CHARS = 500;
// Slugs are the ones the bundle loader accepts.
const SLUG = /^[a-z0-9-]+$/;

// A valid body holds at most 500 characters of question; anything far larger only costs parsing.
const MAX_BODY_BYTES = 4096;

const limitBody = bodyLimit({
  maxSize: MAX_BODY_BYTES,
  onError: (c) =>
    c.json(
      apiError("VALIDATION_FAILED", `Body must be at most ${String(MAX_BODY_BYTES)} bytes`, {
        field: "body",
      }),
      400,
    ),
});

export const ask = new Hono<AppEnv>().post("/", limitBody, async (c) => {
  // Without the header the request is a visitor's; with a wrong one it is refused (TH-10).
  const evaluation = c.req.header("X-Eval-Token") !== undefined;
  if (evaluation && !hasEvalToken(c.req.raw, c.env)) {
    return c.json(apiError("UNAUTHORIZED", "Invalid evaluation token"), 401);
  }
  let input: unknown;
  try {
    input = await c.req.json();
  } catch {
    return c.json(apiError("VALIDATION_FAILED", "Body must be JSON", { field: "body" }), 400);
  }
  const request = parseAskRequest(input);
  if ("field" in request) {
    return c.json(apiError("VALIDATION_FAILED", request.message, { field: request.field }), 400);
  }
  const pipeline = choosePipeline(evaluation, request.pipeline);
  if (pipeline instanceof PipelineError) {
    return c.json(apiError("VALIDATION_FAILED", pipeline.message, { field: "pipeline" }), 400);
  }
  const result = await withDb(c.env, async (db) =>
    (await db.corpusExists(request.scope.corpus))
      ? retrieve(db, request.question, pipeline, request.scope, (space) => embedderFor(space, c.env))
      : null,
  );
  if (result === null) {
    return c.json(apiError("NOT_FOUND", "Corpus not found", { field: "corpus" }), 404);
  }
  logFailedStages(c.get("requestId"), result.stages);
  const { hits } = result;
  return c.json({
    answer: null,
    citations: hits.map(toCitation),
    moments: hits.map(({ moment_id, text, score }): Moment => ({ moment_id, text, score })),
    abstained: hits.length === 0,
    // Always extractive until generation lands (T-023), so always degraded for now.
    degraded: true,
    trace_id: c.get("requestId"),
    usage: { cost_usd: 0, ms: Date.now() - c.get("startedAt") },
    ...(evaluation ? { stages: result.stages } : {}),
  });
});

// A visitor's pipeline is ignored, whatever it holds.
function choosePipeline(evaluation: boolean, input: unknown): Pipeline | PipelineError {
  try {
    return evaluation ? parsePipeline(input) : SERVED_PIPELINE;
  } catch (error) {
    if (error instanceof PipelineError) {
      return error;
    }
    throw error;
  }
}

// Only the stage and its status: the question never reaches the log (TH-13).
function logFailedStages(requestId: string, stages: Stage[]): void {
  for (const stage of stages.filter((s) => s.status !== "ok")) {
    console.error(JSON.stringify({ request_id: requestId, stage: stage.name, error: stage.status }));
  }
}

function parseAskRequest(input: unknown): AskRequest | Invalid {
  if (typeof input !== "object" || input === null || Array.isArray(input)) {
    return { field: "body", message: "Body must be a JSON object" };
  }
  const { question, corpus, video_id: videoId, pipeline } = input as Record<string, unknown>;
  if (!isQuestion(question)) {
    return {
      field: "question",
      message: `question must be 1 to ${String(MAX_QUESTION_CHARS)} characters, not blank`,
    };
  }
  if (typeof corpus !== "string" || !SLUG.test(corpus)) {
    return { field: "corpus", message: "corpus must be a slug of a-z, 0-9 and -" };
  }
  if (videoId === undefined) {
    return { question, scope: { corpus }, pipeline };
  }
  if (!isId(videoId)) {
    return { field: "video_id", message: "video_id must be a positive integer" };
  }
  return { question, scope: { corpus, videoId }, pipeline };
}

function isQuestion(value: unknown): value is string {
  // Counts code points, as maxLength does in api/openapi.yaml.
  return typeof value === "string" && value.trim() !== "" && Array.from(value).length <= MAX_QUESTION_CHARS;
}

function isId(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 1;
}

function toCitation(hit: MomentHit): Citation {
  const { moment_id, video_slug, source_url, t_start_s, t_end_s } = hit;
  const { slide_idx, keyframe_key, slide_text } = hit;
  return {
    moment_id,
    video_slug,
    source_url,
    t_start_s,
    t_end_s,
    slide_idx,
    keyframe_key,
    slide_text,
    deep_link: source_url === null ? null : deepLink(source_url, t_start_s),
  };
}

// The link ends up in an href or a player src, where any other scheme could run script (TH-9).
function deepLink(sourceUrl: string, startSeconds: number): string | null {
  const url = URL.parse(sourceUrl);
  if (url === null || (url.protocol !== "https:" && url.protocol !== "http:")) {
    return null;
  }
  url.hash = `t=${String(Math.floor(startSeconds))}`;
  return url.href;
}

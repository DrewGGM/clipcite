/// <reference types="node" />
// Runs the Worker in the local Workers runtime against the PostgreSQL from docker compose,
// with the `mini` fixture loaded: `uv run clipcite index load py/tests/fixtures/mini/clase-01`.
import { readFileSync } from "node:fs";

import Ajv2020 from "ajv/dist/2020";
import postgres from "postgres";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { unstable_dev, type Unstable_DevWorker } from "wrangler";
import { parse } from "yaml";

import { DbError, withDb } from "../../src/db";

const dsn = process.env.CLIPCITE_DSN;
if (!dsn) {
  throw new Error("CLIPCITE_DSN is not set; export it from .env");
}

// The spec holds OpenAPI keywords around its JSON Schemas, which strict mode rejects.
const ajv = new Ajv2020({ strict: false });
ajv.addSchema(parse(readFileSync("openapi.yaml", "utf8")) as object, "openapi");

let worker: Unstable_DevWorker;
let clase01Id: number;
// The dev server answers with the fetch types of Node, not those of the Workers runtime.
type WorkerResponse = Awaited<ReturnType<Unstable_DevWorker["fetch"]>>;

beforeAll(async () => {
  const sql = postgres(dsn, { max: 1 });
  try {
    const [row] = await sql<[{ id: string }]>`
      SELECT v.id FROM video AS v JOIN corpus AS c ON c.id = v.corpus_id
      WHERE c.slug = 'mini' AND v.slug = 'clase-01'`;
    clase01Id = Number(row.id);
  } finally {
    await sql.end();
  }
  worker = await unstable_dev("src/index.ts", {
    config: "wrangler.jsonc",
    vars: { CLIPCITE_DSN: dsn },
    experimental: { disableExperimentalWarning: true },
  });
}, 60_000);

afterAll(async () => {
  await worker.stop();
});

/** Returns the JSON body after checking it against the response schema of the spec. */
async function contractBody(res: WorkerResponse, method: string, path: string): Promise<unknown> {
  const body: unknown = await res.json();
  const pointer = [
    "paths",
    path.replaceAll("/", "~1"),
    method,
    "responses",
    String(res.status),
    "content",
    "application~1json",
    "schema",
  ].join("/");
  const validate = ajv.compile({ $ref: `openapi#/${pointer}` });
  validate(body);
  expect(validate.errors ?? []).toEqual([]);
  return body;
}

function ask(body: object): Promise<WorkerResponse> {
  return worker.fetch("/v1/ask", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

interface AskBody {
  citations: { moment_id: number; video_slug: string; t_start_s: number; deep_link: string }[];
  moments: { moment_id: number; text: string; score: number }[];
  abstained: boolean;
}

describe("GET /v1/health", () => {
  it("counts the loaded videos", async () => {
    const res = await worker.fetch("/v1/health");

    expect(res.status).toBe(200);
    const body = (await contractBody(res, "get", "/v1/health")) as { index_videos: number };
    expect(body.index_videos).toBeGreaterThanOrEqual(1);
  });
});

describe("POST /v1/ask", () => {
  it("cites first the only moment that holds the word, linked at its start second", async () => {
    const res = await ask({ question: "¿Qué es la matrícula?", corpus: "mini" });

    expect(res.status).toBe(200);
    const body = (await contractBody(res, "post", "/v1/ask")) as AskBody;
    expect(body.abstained).toBe(false);
    expect(body.moments).toHaveLength(1);
    expect(body.moments[0]?.text).toContain("matrícula");
    expect(body.citations[0]).toMatchObject({
      moment_id: body.moments[0]?.moment_id,
      video_slug: "clase-01",
      t_start_s: 58,
    });
    expect(body.citations[0]?.deep_link).toMatch(/[^0-9]58$/);
  });

  it("ranks the moments by descending lexical score", async () => {
    const res = await ask({ question: "clave primaria", corpus: "mini" });

    const body = (await contractBody(res, "post", "/v1/ask")) as AskBody;
    const scores = body.moments.map((m) => m.score);
    expect(new Set(scores).size).toBeGreaterThan(1);
    expect(scores).toEqual(scores.toSorted((a, b) => b - a));
  });

  it("returns only moments of the requested video, and none for an unknown video", async () => {
    // "claves primarias" also matches clase-02 when that video is loaded.
    const own = await ask({ question: "claves primarias", corpus: "mini", video_id: clase01Id });
    const unknown = await ask({ question: "claves primarias", corpus: "mini", video_id: 2e9 });

    const ownBody = (await contractBody(own, "post", "/v1/ask")) as AskBody;
    expect(ownBody.citations.length).toBeGreaterThan(0);
    expect(new Set(ownBody.citations.map((c) => c.video_slug))).toEqual(new Set(["clase-01"]));
    const unknownBody = (await contractBody(unknown, "post", "/v1/ask")) as AskBody;
    expect(unknownBody).toMatchObject({ abstained: true, citations: [], moments: [] });
  });

  it("abstains when no moment matches", async () => {
    const res = await ask({ question: "fotosíntesis", corpus: "mini" });

    const body = (await contractBody(res, "post", "/v1/ask")) as AskBody;
    expect(body).toMatchObject({ abstained: true, citations: [], moments: [] });
  });
});

describe("POST /v1/ask slides", () => {
  it("gives each citation the key and the text of the slide on screen", async () => {
    const res = await ask({ question: "¿Qué es la matrícula?", corpus: "mini" });

    const body = (await contractBody(res, "post", "/v1/ask")) as AskBody;
    expect(body.citations[0]).toMatchObject({
      slide_idx: 2,
      keyframe_key: "mini/clase-01/keyframes/02.png",
      slide_text: expect.stringMatching(/^Claves foráneas\n/) as unknown,
    });
  });
});

describe("POST /v1/ask errors", () => {
  it.each([
    ["an empty question", ""],
    ["a question over 500 characters", "a".repeat(501)],
  ])("rejects %s with 400 VALIDATION_FAILED", async (_case, question) => {
    const res = await ask({ question, corpus: "mini" });

    expect(res.status).toBe(400);
    const body = await contractBody(res, "post", "/v1/ask");
    expect(body).toMatchObject({ error: { code: "VALIDATION_FAILED" } });
  });

  it("answers 404 NOT_FOUND for a corpus that does not exist", async () => {
    const res = await ask({ question: "tablas", corpus: "no-such-corpus" });

    expect(res.status).toBe(404);
    const body = await contractBody(res, "post", "/v1/ask");
    expect(body).toMatchObject({ error: { code: "NOT_FOUND" } });
  });
});

describe("withDb", () => {
  it("wraps a refused connection in DbError", async () => {
    const closedPort = { CLIPCITE_DSN: "postgresql://clipcite:clipcite@127.0.0.1:1/clipcite" };

    await expect(withDb(closedPort, (db) => db.countVideos())).rejects.toBeInstanceOf(DbError);
  });
});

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
import { embedderFor } from "../../src/providers/models";

const dsn = process.env.CLIPCITE_DSN;
if (!dsn) {
  throw new Error("CLIPCITE_DSN is not set; export it from .env");
}

// The spec holds OpenAPI keywords around its JSON Schemas, which strict mode rejects.
const ajv = new Ajv2020({ strict: false });
ajv.addSchema(parse(readFileSync("openapi.yaml", "utf8")) as object, "openapi");

let worker: Unstable_DevWorker;
let clase01Id: number;
const EVAL_TOKEN = "integration-eval-token";
// A corpus of its own, embedded with the fake model, so the dense leg runs end to end.
const DENSE_CORPUS = "int-dense-leg";
const DENSE_TEXT = "Las ondas de presión viajan por el conducto a la velocidad del sonido.";
const OTHER_TEXT = "El balance de energía del volumen de control incluye el trabajo de las fuerzas.";
// The dev server answers with the fetch types of Node, not those of the Workers runtime.
type WorkerResponse = Awaited<ReturnType<Unstable_DevWorker["fetch"]>>;

beforeAll(async () => {
  const sql = postgres(dsn, { max: 1 });
  try {
    const [row] = await sql<[{ id: string }]>`
      SELECT v.id FROM video AS v JOIN corpus AS c ON c.id = v.corpus_id
      WHERE c.slug = 'mini' AND v.slug = 'clase-01'`;
    clase01Id = Number(row.id);
    await insertDenseCorpus(sql);
  } finally {
    await sql.end();
  }
  worker = await unstable_dev("src/index.ts", {
    config: "wrangler.jsonc",
    vars: { CLIPCITE_DSN: dsn, EVAL_TOKEN },
    experimental: { disableExperimentalWarning: true },
  });
}, 60_000);

afterAll(async () => {
  await worker.stop();
  const sql = postgres(dsn, { max: 1 });
  try {
    await deleteDenseCorpus(sql);
  } finally {
    await sql.end();
  }
});

async function insertDenseCorpus(sql: postgres.Sql): Promise<void> {
  await deleteDenseCorpus(sql);
  const embedder = embedderFor("fake:shake256-v1", {});
  if (embedder === null) {
    throw new Error("the fake space has no adapter");
  }
  const vector = async (text: string) => `[${(await embedder.embedQuery(text)).join(",")}]`;
  const [video] = await sql<[{ id: string }]>`
    WITH c AS (
      INSERT INTO corpus (slug, visibility, title) VALUES (${DENSE_CORPUS}, 'public', 'int')
      RETURNING id
    )
    INSERT INTO video (corpus_id, slug, duration_s, content_sha256)
    SELECT id, 'v1', 60, 'int-dense' FROM c RETURNING id`;
  // The other moment goes first, so a lower id cannot be what puts the right one on top.
  for (const [start, text] of [[30, OTHER_TEXT], [0, DENSE_TEXT]] as const) {
    await sql`
      INSERT INTO moment (video_id, t_start_s, t_end_s, text, embedding, embedding_model)
      VALUES (${video.id}, ${start}, ${start + 30}, ${text}, ${await vector(text)}::halfvec,
              'fake:shake256-v1')`;
  }
}

async function deleteDenseCorpus(sql: postgres.Sql): Promise<void> {
  await sql`DELETE FROM moment WHERE video_id IN (SELECT v.id FROM video v JOIN corpus c
            ON c.id = v.corpus_id WHERE c.slug = ${DENSE_CORPUS})`;
  await sql`DELETE FROM video
            WHERE corpus_id IN (SELECT id FROM corpus WHERE slug = ${DENSE_CORPUS})`;
  await sql`DELETE FROM corpus WHERE slug = ${DENSE_CORPUS}`;
}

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

function ask(body: object, token?: string): Promise<WorkerResponse> {
  const evaluation: Record<string, string> = token === undefined ? {} : { "X-Eval-Token": token };
  return worker.fetch("/v1/ask", {
    method: "POST",
    headers: { "content-type": "application/json", ...evaluation },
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

describe("POST /v1/ask pipeline", () => {
  interface Staged {
    citations: { moment_id: number; t_start_s: number }[];
    stages?: { name: string; status: string }[];
  }

  it("ignores a visitor's pipeline and reports no stages", async () => {
    const res = await ask({
      question: "¿Qué es la matrícula?",
      corpus: "mini",
      pipeline: { dense: true },
    });

    expect(res.status).toBe(200);
    const body = (await contractBody(res, "post", "/v1/ask")) as Staged;
    expect(body.stages).toBeUndefined();
  });

  it("refuses a wrong evaluation token with 401 UNAUTHORIZED", async () => {
    const res = await ask({ question: "tablas", corpus: "mini" }, "not-the-token");

    expect(res.status).toBe(401);
    const body = await contractBody(res, "post", "/v1/ask");
    expect(body).toMatchObject({ error: { code: "UNAUTHORIZED" } });
  });

});

describe("POST /v1/ask evaluation pipeline", () => {
  interface Staged {
    citations: { moment_id: number; t_start_s: number }[];
    stages?: { name: string; status: string }[];
  }

  it("runs the evaluator's lexical pipeline without the embedder", async () => {
    const res = await ask(
      { question: "¿Qué es la matrícula?", corpus: "mini", pipeline: { dense: false } },
      EVAL_TOKEN,
    );

    const body = (await contractBody(res, "post", "/v1/ask")) as Staged;
    expect(body.stages?.map((s) => s.name)).toEqual(["search"]);
  });

  it("finds a moment by the dense leg alone, with the corpus's embedding model", async () => {
    // With the lexical leg off, the moment is found only through the vector of its own text.
    const res = await ask(
      { question: DENSE_TEXT, corpus: DENSE_CORPUS, pipeline: { lexical: false, dense: true } },
      EVAL_TOKEN,
    );

    const body = (await contractBody(res, "post", "/v1/ask")) as Staged;
    expect(body.stages?.map((s) => [s.name, s.status])).toEqual([
      ["embed", "ok"],
      ["search", "ok"],
    ]);
    expect(body.citations.map((c) => c.t_start_s)).toEqual([0, 30]);
  });
});

describe("withDb", () => {
  it("wraps a refused connection in DbError", async () => {
    const closedPort = { CLIPCITE_DSN: "postgresql://clipcite:clipcite@127.0.0.1:1/clipcite" };

    await expect(withDb(closedPort, (db) => db.countVideos())).rejects.toBeInstanceOf(DbError);
  });
});

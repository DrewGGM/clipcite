import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";

import { DbError, withDb, type Db, type MomentHit } from "../src/db";
import app from "../src/index";

vi.mock(import("../src/db"), async (importOriginal) => ({
  ...(await importOriginal()),
  withDb: vi.fn(),
}));

const EVAL_TOKEN = "token-of-the-harness";
const env = { CLIPCITE_DSN: "postgresql://unused", EVAL_TOKEN };

const foreignKey: MomentHit = {
  moment_id: 4,
  text: "Una clave foránea guarda el valor de la clave primaria de otra tabla.",
  score: 0.0608,
  lex_rank: 1,
  dense_rank: null,
  video_slug: "clase-01",
  source_url: "https://example.org/clipcite/mini/clase-01",
  t_start_s: 58,
  t_end_s: 80,
  slide_idx: 2,
  keyframe_key: "mini/clase-01/keyframes/02.png",
  slide_text: "Claves foráneas\nEnlazan una tabla con otra",
};

function fakeDb(overrides: Partial<Db> = {}): Db {
  return {
    countVideos: () => Promise.resolve(2),
    corpusExists: () => Promise.resolve(true),
    embeddingModels: () => Promise.resolve([]),
    searchMoments: () => Promise.resolve([foreignKey]),
    ...overrides,
  };
}

function useDb(db: Db): void {
  vi.mocked(withDb).mockImplementation((_env, run) => run(db));
}

function ask(body: unknown, token?: string): Promise<Response> {
  const headers: Record<string, string> = token === undefined ? {} : { "X-Eval-Token": token };
  return Promise.resolve(
    app.request(
      "/v1/ask",
      { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body), headers },
      env,
    ),
  );
}

let log: MockInstance<typeof console.log>;
let logError: MockInstance<typeof console.error>;

beforeEach(() => {
  log = vi.spyOn(console, "log").mockImplementation(() => undefined);
  logError = vi.spyOn(console, "error").mockImplementation(() => undefined);
  useDb(fakeDb());
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

describe("POST /v1/ask results", () => {
  it("returns each lexical hit as a moment and a citation, in extractive mode", async () => {
    const res = await ask({ question: "¿Qué guarda una clave foránea?", corpus: "mini" });

    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body).toEqual({
      answer: null,
      citations: [
        {
          moment_id: 4,
          video_slug: "clase-01",
          source_url: "https://example.org/clipcite/mini/clase-01",
          t_start_s: 58,
          t_end_s: 80,
          slide_idx: 2,
          keyframe_key: "mini/clase-01/keyframes/02.png",
          slide_text: foreignKey.slide_text,
          deep_link: "https://example.org/clipcite/mini/clase-01#t=58",
        },
      ],
      moments: [{ moment_id: 4, text: foreignKey.text, score: 0.0608 }],
      abstained: false,
      degraded: true,
      trace_id: expect.stringMatching(/^[0-9a-f-]{36}$/) as unknown,
      usage: { cost_usd: 0, ms: expect.any(Number) as unknown },
    });
  });

  it("searches the corpus, and the video when given, for at most 8 moments", async () => {
    const searchMoments = vi.fn<Db["searchMoments"]>().mockResolvedValue([]);
    useDb(fakeDb({ searchMoments }));

    await ask({ question: "claves", corpus: "mini", video_id: 3 });
    await ask({ question: "claves", corpus: "mini" });

    const lexical = { qvec: null, k: 8, lexical: true, dense: false };
    expect(searchMoments.mock.calls).toEqual([
      [{ question: "claves", corpus: "mini", videoId: 3, ...lexical }],
      [{ question: "claves", corpus: "mini", ...lexical }],
    ]);
  });
});

describe("POST /v1/ask citations", () => {
  it("links to the whole second of the start, and to nothing without a source", async () => {
    const midSecond = { ...foreignKey, t_start_s: 14.2 };
    const privateVideo = { ...foreignKey, moment_id: 9, source_url: null };
    useDb(fakeDb({ searchMoments: () => Promise.resolve([midSecond, privateVideo]) }));

    const body = (await (await ask({ question: "tabla", corpus: "mini" })).json()) as {
      citations: { deep_link: string | null }[];
    };

    expect(body.citations.map((c) => c.deep_link)).toEqual([
      "https://example.org/clipcite/mini/clase-01#t=14",
      null,
    ]);
  });

  it.each([
    ["a script URL", "javascript:alert(1)"],
    ["a data URL", "data:text/html,<script>alert(1)</script>"],
    ["a malformed URL", "not a url"],
  ])("gives no link for a source that is %s", async (_case, sourceUrl) => {
    useDb(fakeDb({ searchMoments: () => Promise.resolve([{ ...foreignKey, source_url: sourceUrl }]) }));

    const res = await ask({ question: "tabla", corpus: "mini" });

    expect(res.status).toBe(200);
    const body = (await res.json()) as { citations: { deep_link: string | null }[] };
    expect(body.citations.map((c) => c.deep_link)).toEqual([null]);
  });

  it("abstains when no moment matches", async () => {
    useDb(fakeDb({ searchMoments: () => Promise.resolve([]) }));

    const body = (await (await ask({ question: "fotosíntesis", corpus: "mini" })).json()) as {
      abstained: boolean;
      citations: unknown[];
      moments: unknown[];
    };

    expect(body).toMatchObject({ abstained: true, citations: [], moments: [] });
  });
});

describe("POST /v1/ask validation", () => {
  it.each([
    ["ASCII letters", "a"],
    ["emoji outside the BMP", "\u{1F4DA}"],
  ])("accepts a question of exactly 500 characters in %s", async (_case, char) => {
    const res = await ask({ question: char.repeat(500), corpus: "mini" });

    expect(res.status).toBe(200);
  });

  it.each([
    ["an empty question", { question: "", corpus: "mini" }, "question"],
    ["a blank question", { question: "   ", corpus: "mini" }, "question"],
    ["a question over 500 characters", { question: "a".repeat(501), corpus: "mini" }, "question"],
    [
      "a question over 500 emoji",
      { question: "\u{1F4DA}".repeat(501), corpus: "mini" },
      "question",
    ],
    ["a missing question", { corpus: "mini" }, "question"],
    ["a question that is not a string", { question: 7, corpus: "mini" }, "question"],
    ["a missing corpus", { question: "tablas" }, "corpus"],
    ["a corpus that is not a slug", { question: "tablas", corpus: "Mini!" }, "corpus"],
    ["a video_id of zero", { question: "tablas", corpus: "mini", video_id: 0 }, "video_id"],
    ["a fractional video_id", { question: "tablas", corpus: "mini", video_id: 1.5 }, "video_id"],
    ["a video_id given as text", { question: "tablas", corpus: "mini", video_id: "1" }, "video_id"],
    ["a body that is not an object", ["tablas"], "body"],
    ["a body that is not JSON", "{question", "body"],
    [
      "a body over 4096 bytes",
      { question: "tablas", corpus: "mini", pad: "a".repeat(4096) },
      "body",
    ],
  ])("rejects %s with 400 VALIDATION_FAILED", async (_case, body, field) => {
    const res = await ask(body);

    expect(res.status).toBe(400);
    expect(await res.json()).toEqual({
      error: { code: "VALIDATION_FAILED", message: expect.any(String) as unknown, details: { field } },
    });
    expect(withDb).not.toHaveBeenCalled();
  });
});

describe("POST /v1/ask pipeline", () => {
  const question = { question: "claves", corpus: "mini" };

  it("ignores a visitor's pipeline and answers without stages", async () => {
    const searchMoments = vi.fn<Db["searchMoments"]>().mockResolvedValue([foreignKey]);
    const embeddingModels = vi.fn<Db["embeddingModels"]>().mockResolvedValue(["fake:shake256-v1"]);
    useDb(fakeDb({ searchMoments, embeddingModels }));

    const res = await ask({ ...question, pipeline: { lexical: false, dense: true, rerank: 7 } });

    expect(res.status).toBe(200);
    expect(await res.json()).not.toHaveProperty("stages");
    expect(embeddingModels).not.toHaveBeenCalled();
    expect(searchMoments.mock.calls[0]?.[0]).toMatchObject({ lexical: true, dense: false });
  });

  it.each([["a wrong token", "token-of-the-harnesX"], ["an empty token", ""]])(
    "answers 401 UNAUTHORIZED to %s, before reading the body",
    async (_, token) => {
      const res = await ask("not json", token);

      expect(res.status).toBe(401);
      expect(await res.json()).toEqual({
        error: { code: "UNAUTHORIZED", message: "Invalid evaluation token" },
      });
      expect(withDb).not.toHaveBeenCalled();
    },
  );
});

describe("POST /v1/ask evaluation pipeline", () => {
  const question = { question: "claves", corpus: "mini" };

  it("runs the evaluator's pipeline and reports its stages", async () => {
    const embeddingModels = vi.fn<Db["embeddingModels"]>();
    useDb(fakeDb({ embeddingModels }));

    const res = await ask({ ...question, pipeline: { dense: false } }, EVAL_TOKEN);
    const body = (await res.json()) as { stages: unknown };

    expect(res.status).toBe(200);
    expect(embeddingModels).not.toHaveBeenCalled();
    expect(body.stages).toEqual([{ name: "search", ms: expect.any(Number) as unknown, status: "ok" }]);
  });

  it("embeds the question in the corpus's space for the dense leg", async () => {
    const searchMoments = vi.fn<Db["searchMoments"]>().mockResolvedValue([foreignKey]);
    useDb(fakeDb({ searchMoments, embeddingModels: () => Promise.resolve(["fake:shake256-v1"]) }));

    const res = await ask({ ...question, pipeline: { dense: true } }, EVAL_TOKEN);
    const body = (await res.json()) as { stages: { name: string; status: string }[] };

    expect(body.stages.map((s) => [s.name, s.status])).toEqual([
      ["embed", "ok"],
      ["search", "ok"],
    ]);
    expect(searchMoments.mock.calls[0]?.[0].qvec).toHaveLength(1024);
    expect(searchMoments.mock.calls[0]?.[0]).toMatchObject({ lexical: true, dense: true });
  });

  it("logs a dense leg that could not run, without the question", async () => {
    useDb(fakeDb({ embeddingModels: () => Promise.resolve(["local_st:Qwen/Qwen3-Embedding-0.6B"]) }));

    const res = await ask({ ...question, pipeline: { dense: true } }, EVAL_TOKEN);

    expect(res.status).toBe(200);
    const lines = logError.mock.calls.map(([line]) => JSON.parse(String(line)) as unknown);
    expect(lines).toEqual([
      { request_id: expect.any(String) as unknown, stage: "embed", error: "unavailable" },
    ]);
  });

  it("answers 400 to an evaluator's malformed pipeline", async () => {
    const res = await ask({ ...question, pipeline: { rerank: true } }, EVAL_TOKEN);

    expect(res.status).toBe(400);
    expect(await res.json()).toMatchObject({ error: { details: { field: "pipeline" } } });
  });
});

describe("POST /v1/ask unknown corpus", () => {
  it("answers 404 NOT_FOUND for a corpus that does not exist", async () => {
    const searchMoments = vi.fn<Db["searchMoments"]>();
    useDb(fakeDb({ corpusExists: () => Promise.resolve(false), searchMoments }));

    const res = await ask({ question: "tablas", corpus: "no-such-corpus" });

    expect(res.status).toBe(404);
    expect(await res.json()).toEqual({
      error: { code: "NOT_FOUND", message: "Corpus not found", details: { field: "corpus" } },
    });
    expect(searchMoments).not.toHaveBeenCalled();
  });
});

describe("GET /v1/health", () => {
  it("reports the number of videos in the index", async () => {
    const res = await app.request("/v1/health", {}, env);

    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ status: "ok", index_videos: 2 });
  });
});

describe("failures", () => {
  it("answers 503 UPSTREAM_UNAVAILABLE when the database fails", async () => {
    const refused = Object.assign(new Error("connect ECONNREFUSED"), { code: "ECONNREFUSED" });
    vi.mocked(withDb).mockRejectedValue(new DbError(refused));

    const res = await app.request("/v1/health", {}, env);

    expect(res.status).toBe(503);
    expect(await res.json()).toEqual({
      error: { code: "UPSTREAM_UNAVAILABLE", message: "The database is unavailable" },
    });
    expect(logError).toHaveBeenCalledWith(
      JSON.stringify({ request_id: lastRequestId(), stage: "db", error: "ECONNREFUSED" }),
    );
  });

  it("answers 500 INTERNAL for any other failure", async () => {
    vi.mocked(withDb).mockRejectedValue(new TypeError("boom"));

    const res = await ask({ question: "tablas", corpus: "mini" });

    expect(res.status).toBe(500);
    expect(await res.json()).toEqual({
      error: { code: "INTERNAL", message: "Unexpected failure" },
    });
    expect(logError).toHaveBeenCalledWith(
      JSON.stringify({ request_id: lastRequestId(), stage: "handler", error: "TypeError" }),
    );
  });
});

describe("request log", () => {
  it("writes one JSON line per request with id, route, status and duration, and no question", async () => {
    const question = "¿Dónde vive la llave secreta del estudiante?";

    await ask({ question, corpus: "mini" });

    expect(log).toHaveBeenCalledTimes(1);
    const line = String(log.mock.calls[0]?.[0]);
    expect(JSON.parse(line)).toEqual({
      request_id: expect.stringMatching(/^[0-9a-f-]{36}$/) as unknown,
      route: "/v1/ask",
      status: 200,
      duration_ms: expect.any(Number) as unknown,
    });
    expect(line).not.toContain("llave secreta");
  });

  it("uses the request id as the trace id", async () => {
    const body = (await (await ask({ question: "tablas", corpus: "mini" })).json()) as {
      trace_id: string;
    };

    expect(lastRequestId()).toBe(body.trace_id);
  });
});

function lastRequestId(): string {
  const line = String(log.mock.calls.at(-1)?.[0]);
  return (JSON.parse(line) as { request_id: string }).request_id;
}

/// <reference types="node" />
import { readFileSync } from "node:fs";

import { afterEach, describe, expect, it, vi } from "vitest";

import type { Db, MomentHit, SearchArgs } from "../src/db";
import type { Embedder } from "../src/providers/embedder";
import { shake256 } from "../src/providers/fake";
import { EMBEDDERS, embedderFor } from "../src/providers/models";
import { PipelineError, SERVED_PIPELINE, parsePipeline, type Pipeline } from "../src/retrieval/pipeline";
import { EMBED_TIMEOUT_MS, retrieve } from "../src/retrieval/search";

const row: MomentHit = {
  moment_id: 4,
  text: "Una clave foránea guarda el valor de la clave primaria de otra tabla.",
  score: 0.0328,
  lex_rank: 1,
  dense_rank: null,
  video_slug: "clase-01",
  source_url: "https://example.org/clipcite/mini/clase-01",
  t_start_s: 58,
  t_end_s: 80,
  slide_idx: 2,
  keyframe_key: "mini/clase-01/keyframes/02.png",
  slide_text: "Claves foráneas",
};

const DENSE: Pipeline = { ...SERVED_PIPELINE, lexical: true, dense: true };
const SPACE = "fake:shake256-v1";

function fakeDb(models: string[] = [SPACE]): Db & { searches: SearchArgs[] } {
  const searches: SearchArgs[] = [];
  return {
    searches,
    countVideos: () => Promise.resolve(1),
    corpusExists: () => Promise.resolve(true),
    embeddingModels: () => Promise.resolve(models),
    searchMoments: (args) => {
      searches.push(args);
      return Promise.resolve([row]);
    },
  };
}

function embedderOf(embedQuery: Embedder["embedQuery"]): Embedder & { calls: number } {
  const embedder = {
    space: SPACE,
    calls: 0,
    embedQuery: (text: string) => {
      embedder.calls += 1;
      return embedQuery(text);
    },
  };
  return embedder;
}

const unit = (n: number): number[] => Array.from({ length: 1024 }, (_, i) => (i === n ? 1 : 0));

afterEach(() => {
  vi.useRealTimers();
});

describe("parsePipeline", () => {
  it("is the served pipeline when nothing is asked", () => {
    expect(parsePipeline(undefined)).toEqual(SERVED_PIPELINE);
    expect(parsePipeline({})).toEqual(SERVED_PIPELINE);
  });

  it("takes the legs it is given and the served value of the rest", () => {
    expect(parsePipeline({ dense: true })).toEqual({ ...SERVED_PIPELINE, dense: true });
    expect(parsePipeline({ lexical: false, dense: true })).toEqual({
      ...SERVED_PIPELINE,
      lexical: false,
      dense: true,
    });
  });

  it.each([
    [null, "object"],
    [[], "object"],
    [{ lexical: "yes" }, "lexical"],
    [{ hybrid: true }, "hybrid"],
    [{ lexical: false, dense: false }, "leg"],
    // Stages that do not exist yet are refused, so a run never reports one that did not run.
    [{ rerank: true }, "rerank"],
    [{ graph: true }, "graph"],
    [{ generate: true }, "generate"],
    [{ slideText: true }, "slideText"],
    [{ generator: "x" }, "generator"],
  ])("refuses %j", (input, message) => {
    expect(() => parsePipeline(input)).toThrow(PipelineError);
    expect(() => parsePipeline(input)).toThrow(message);
  });
});

describe("retrieve", () => {
  const scope = { corpus: "mini" };

  it("does not call the embedder without the dense leg", async () => {
    const db = fakeDb();
    const embedder = embedderOf(() => Promise.resolve(unit(0)));
    const result = await retrieve(db, "clave", SERVED_PIPELINE, scope, () => embedder);
    expect(embedder.calls).toBe(0);
    expect(db.searches).toEqual([
      { question: "clave", qvec: null, corpus: "mini", k: 8, lexical: true, dense: false },
    ]);
    expect(result.stages.map((s) => s.name)).toEqual(["search"]);
  });

  it("embeds the question with the adapter of the corpus's vector space", async () => {
    const db = fakeDb();
    const embedder = embedderOf(() => Promise.resolve(unit(3)));
    const spaces: string[] = [];
    const result = await retrieve(db, "clave", DENSE, { corpus: "mini", videoId: 7 }, (space) => {
      spaces.push(space);
      return embedder;
    });
    expect(spaces).toEqual([SPACE]);
    expect(db.searches[0]).toEqual({
      question: "clave",
      qvec: unit(3),
      corpus: "mini",
      videoId: 7,
      k: 8,
      lexical: true,
      dense: true,
    });
    expect(result.hits).toEqual([row]);
    expect(result.stages.map((s) => [s.name, s.status])).toEqual([
      ["embed", "ok"],
      ["search", "ok"],
    ]);
  });
});

describe("retrieve without a usable query vector", () => {
  const scope = { corpus: "mini" };

  it.each([
    ["no vector space", []],
    ["two vector spaces", [SPACE, "local_st:Qwen/Qwen3-Embedding-0.6B"]],
  ])("searches lexically, degraded, for a corpus with %s", async (_, models) => {
    const db = fakeDb(models);
    const embedder = embedderOf(() => Promise.resolve(unit(0)));
    const result = await retrieve(db, "clave", DENSE, scope, () => embedder);
    expect(embedder.calls).toBe(0);
    expect(db.searches[0]).toMatchObject({ qvec: null, lexical: true, dense: false });
    expect(result.stages[0]).toMatchObject({ name: "embed", status: "unavailable" });
  });

  it("searches lexically, degraded, when no adapter serves the space", async () => {
    const db = fakeDb();
    const result = await retrieve(db, "clave", DENSE, scope, () => null);
    expect(db.searches[0]).toMatchObject({ qvec: null, dense: false });
    expect(result.stages[0]).toMatchObject({ name: "embed", status: "unavailable" });
  });
});

describe("retrieve with a failing embedder", () => {
  const scope = { corpus: "mini" };

  it.each([
    ["fails", () => Promise.reject(new Error("upstream")), "failed"],
    ["answers all zeros", () => Promise.resolve(unit(-1)), "failed"],
    ["answers a short vector", () => Promise.resolve([1, 0]), "failed"],
    ["answers NaN", () => Promise.resolve(unit(0).map((x) => x / 0)), "failed"],
  ])(
    "falls back to the lexical leg when the embedder %s",
    async (_, embedQuery: () => Promise<number[]>, status) => {
      const db = fakeDb();
      const embedder = embedderOf(embedQuery);
      // Even a dense-only request keeps an answer: the lexical leg takes over.
      const denseOnly = { ...DENSE, lexical: false };
      const result = await retrieve(db, "clave", denseOnly, scope, () => embedder);
      expect(db.searches[0]).toMatchObject({ qvec: null, lexical: true, dense: false });
      expect(result.stages[0]).toMatchObject({ name: "embed", status });
    },
  );
});

describe("retrieve and the embedder's time and scale", () => {
  const scope = { corpus: "mini" };

  it("gives up on an embedder slower than 3 s", async () => {
    vi.useFakeTimers();
    const db = fakeDb();
    const embedder = embedderOf(() => new Promise<number[]>(() => undefined));
    const pending = retrieve(db, "clave", DENSE, scope, () => embedder);
    await vi.advanceTimersByTimeAsync(EMBED_TIMEOUT_MS);
    const result = await pending;
    expect(EMBED_TIMEOUT_MS).toBe(3000);
    expect(db.searches[0]).toMatchObject({ qvec: null, lexical: true, dense: false });
    expect(result.stages[0]).toMatchObject({ name: "embed", status: "timeout" });
  });

  it("waits for an embedder that answers just within 3 s, and leaves no timer behind", async () => {
    vi.useFakeTimers();
    const db = fakeDb();
    const late = () =>
      new Promise<number[]>((resolve) => {
        setTimeout(() => {
          resolve(unit(5));
        }, EMBED_TIMEOUT_MS - 1);
      });
    const pending = retrieve(db, "clave", DENSE, scope, () => embedderOf(late));
    await vi.advanceTimersByTimeAsync(EMBED_TIMEOUT_MS - 1);
    const result = await pending;
    expect(result.stages[0]).toMatchObject({ name: "embed", status: "ok" });
    expect(vi.getTimerCount()).toBe(0);
  });

  it("sends the vector scaled to length 1", async () => {
    const db = fakeDb();
    const long = unit(2).map((x) => x * 40000);
    await retrieve(db, "clave", DENSE, scope, () => embedderOf(() => Promise.resolve(long)));
    expect(db.searches[0]?.qvec).toEqual(unit(2));
  });
});

describe("providers", () => {
  it("names the models of py/clipcite/providers/models.toml", () => {
    const toml = readFileSync("../py/clipcite/providers/models.toml", "utf8");
    for (const [adapter, { model, dimensions }] of Object.entries(EMBEDDERS)) {
      const section = toml.split(`[embedders.${adapter}]`)[1]?.split("\n[")[0] ?? "";
      expect(section).toContain(`model = "${model}"`);
      expect(section).toContain(`dimensions = ${String(dimensions)}`);
    }
  });

  it("serves the fake space and the hosted one, and nothing else", () => {
    expect(embedderFor("fake:shake256-v1", {})?.space).toBe("fake:shake256-v1");
    expect(embedderFor("local_st:Qwen/Qwen3-Embedding-0.6B@97b0c61", {})).toBeNull();
    expect(embedderFor("fake:other", {})).toBeNull();
    // Without the binding the hosted model cannot run.
    expect(embedderFor("workers_ai:@cf/qwen/qwen3-embedding-0.6b", {})).toBeNull();
  });

  it("computes SHAKE-256 as the reference implementation", () => {
    const hex = (bytes: Uint8Array) =>
      Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    expect(hex(shake256(new Uint8Array(), 8))).toBe("46b9dd2b0ba88d13");
    expect(hex(shake256(new TextEncoder().encode("ñ"), 8))).toBe("11b1ec2bb55ef8f3");
  });

  it("gives the query the vector the Python fake gave the same text", async () => {
    const embedder = embedderFor(SPACE, {});
    if (embedder === null) {
      throw new Error("the fake space has no adapter");
    }
    const vector = await embedder.embedQuery("¿Qué guarda una clave foránea?");
    // From clipcite.providers.fake.FakeEmbedder over the same text.
    expect(vector).toHaveLength(1024);
    expect(vector[0]).toBeCloseTo(-0.021373837183925794, 12);
    expect(vector[1]).toBeCloseTo(-0.015014200583252962, 12);
    expect(vector[3]).toBeCloseTo(0.022462170313507782, 12);
    expect(vector[1023]).toBeCloseTo(-0.042033972627099875, 12);
  });
});

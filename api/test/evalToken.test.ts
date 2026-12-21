import { describe, expect, it } from "vitest";

import { hasEvalToken } from "../src/evalToken";

const TOKEN = "s3cret-token-for-the-harness";

function request(token?: string): Request {
  const headers: Record<string, string> = token === undefined ? {} : { "X-Eval-Token": token };
  return new Request("http://localhost/v1/ask", { method: "POST", headers });
}

describe("hasEvalToken", () => {
  it("accepts exactly the configured token", () => {
    expect(hasEvalToken(request(TOKEN), { EVAL_TOKEN: TOKEN })).toBe(true);
  });

  it.each([
    ["no header", undefined],
    ["an empty header", ""],
    ["another token", "s3cret-token-for-the-harnesS"],
    ["a prefix", TOKEN.slice(0, -1)],
    ["a longer token", `${TOKEN}x`],
  ])("refuses %s", (_, token) => {
    expect(hasEvalToken(request(token), { EVAL_TOKEN: TOKEN })).toBe(false);
  });

  it.each([undefined, ""])("refuses every token when none is configured (%j)", (configured) => {
    const env = configured === undefined ? {} : { EVAL_TOKEN: configured };
    expect(hasEvalToken(request(TOKEN), env)).toBe(false);
    expect(hasEvalToken(request(""), env)).toBe(false);
  });
});

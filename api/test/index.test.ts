import { describe, expect, it } from "vitest";

import app from "../src/index";

describe("unknown route", () => {
  it("answers 404 with the error envelope", async () => {
    const res = await app.request("/v1/no-such-route");

    expect(res.status).toBe(404);
    expect(res.headers.get("content-type")).toMatch(/^application\/json/);
    expect(await res.json()).toEqual({
      error: { code: "NOT_FOUND", message: "Route not found" },
    });
  });
});

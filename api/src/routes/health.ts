import { Hono } from "hono";

import { withDb } from "../db";
import type { AppEnv } from "../env";

export const health = new Hono<AppEnv>().get("/", async (c) => {
  const indexVideos = await withDb(c.env, (db) => db.countVideos());
  return c.json({ status: "ok", index_videos: indexVideos });
});

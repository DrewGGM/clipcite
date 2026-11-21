import { Hono } from "hono";

import { DbError } from "./db";
import type { AppEnv } from "./env";
import { apiError } from "./errors";
import { ask } from "./routes/ask";
import { health } from "./routes/health";

const app = new Hono<AppEnv>();

// The log line carries no body: questions may hold personal data (TH-13).
app.use(async (c, next) => {
  const startedAt = Date.now();
  c.set("requestId", crypto.randomUUID());
  c.set("startedAt", startedAt);
  await next();
  console.log(
    JSON.stringify({
      request_id: c.get("requestId"),
      route: c.req.path,
      status: c.res.status,
      duration_ms: Date.now() - startedAt,
    }),
  );
});

app.route("/v1/health", health);
app.route("/v1/ask", ask);

app.notFound((c) => c.json(apiError("NOT_FOUND", "Route not found"), 404));

// Only the error code is logged: driver messages can quote query parameters.
app.onError((err, c) => {
  const fromDb = err instanceof DbError;
  console.error(
    JSON.stringify({
      request_id: c.get("requestId"),
      stage: fromDb ? "db" : "handler",
      error: errorCode(fromDb ? err.cause : err),
    }),
  );
  return fromDb
    ? c.json(apiError("UPSTREAM_UNAVAILABLE", "The database is unavailable"), 503)
    : c.json(apiError("INTERNAL", "Unexpected failure"), 500);
});

function errorCode(error: unknown): string {
  if (error instanceof Error) {
    const { code } = error as { code?: unknown };
    return typeof code === "string" ? code : error.name;
  }
  return typeof error;
}

export default app;

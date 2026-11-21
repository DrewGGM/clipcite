import { Hono } from "hono";

const app = new Hono();

app.notFound((c) => c.json({ error: { code: "NOT_FOUND", message: "Route not found" } }, 404));

export default app;

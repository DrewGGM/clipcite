import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  // Only the process environment is read: the root .env holds the database password.
  const { CLIPCITE_API_URL } = loadEnv(mode, false, "CLIPCITE_API_URL");
  return {
    plugins: [react()],
    server: {
      // Same origin as when the Worker serves the web as static assets, so no CORS.
      proxy: { "/v1": CLIPCITE_API_URL ?? "http://127.0.0.1:8787" },
    },
  };
});

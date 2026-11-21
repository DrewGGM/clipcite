import { defineConfig, devices } from "@playwright/test";

// Runs against the web and the service from `docker compose up -d --wait`, with the `mini`
// corpus loaded.
export default defineConfig({
  testDir: "e2e",
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: devices["Desktop Chrome"] }],
});

import { defineConfig, devices } from "@playwright/test";
import { readFileSync, existsSync } from "node:fs";

function testDb() {
  if (process.env.TEST_DATABASE_URL) return process.env.TEST_DATABASE_URL;
  if (existsSync(".env.local")) for (const l of readFileSync(".env.local", "utf8").split(/\r?\n/)) { const m = l.match(/^TEST_DATABASE_URL=(.*)$/); if (m) return m[1].trim(); }
  throw new Error("TEST_DATABASE_URL is not set");
}
const PORT = 3200;
export default defineConfig({
  testDir: "./tests/e2e",
  globalSetup: "./tests/e2e/global-setup.ts",
  workers: 1, fullyParallel: false, retries: 0, timeout: 60_000,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${PORT}`, trace: "retain-on-failure" },
  webServer: {
    command: `npx next start -p ${PORT}`,
    port: PORT, reuseExistingServer: false, timeout: 60_000,
    env: { DATABASE_URL: testDb(), COOKIE_SECURE: "false" },
  },
  projects: [
    { name: "api", testMatch: /api\/.*\.spec\.ts/ },                                   // HTTP-level workflows (no browser needed)
    { name: "ui", testMatch: /ui\/.*\.spec\.ts/, use: { ...devices["Desktop Chrome"] } }, // real-browser workflows (needs `npx playwright install chromium`)
  ],
});

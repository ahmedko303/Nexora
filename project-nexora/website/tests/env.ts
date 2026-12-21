import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
export function testDbUrl(): string {
  if (process.env.TEST_DATABASE_URL) return process.env.TEST_DATABASE_URL;
  const f = resolve(__dirname, "../.env.local");
  if (existsSync(f)) for (const l of readFileSync(f, "utf8").split(/\r?\n/)) { const m = l.match(/^TEST_DATABASE_URL=(.*)$/); if (m) return m[1].trim(); }
  throw new Error("TEST_DATABASE_URL is not set");
}

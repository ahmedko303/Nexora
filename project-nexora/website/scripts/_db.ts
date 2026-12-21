import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { Client } from "pg";

export function loadEnv() {
  const f = resolve(__dirname, "../.env.local");
  if (existsSync(f)) {
    for (const line of readFileSync(f, "utf8").split(/\r?\n/)) {
      const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
      if (m && process.env[m[1]] === undefined) process.env[m[1]] = m[2];
    }
  }
  if (!process.env.DATABASE_URL) throw new Error("DATABASE_URL is not set (copy .env.example to website/.env.local)");
  return process.env.DATABASE_URL;
}
export async function connect() {
  const c = new Client({ connectionString: loadEnv() });
  await c.connect();
  return c;
}
export const rootFile = (n: string) => resolve(__dirname, "../../", n);
export const read = (n: string) => readFileSync(rootFile(n), "utf8");

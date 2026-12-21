// Rebuilds the TEST database with DDL + demo data so e2e runs always start from the same state.
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { Client } from "pg";

export default async function setup() {
  let url = process.env.TEST_DATABASE_URL;
  if (!url && existsSync(".env.local")) for (const l of readFileSync(".env.local", "utf8").split(/\r?\n/)) { const m = l.match(/^TEST_DATABASE_URL=(.*)$/); if (m) url = m[1].trim(); }
  if (!url || !/test/i.test(new URL(url).pathname)) throw new Error("e2e needs TEST_DATABASE_URL pointing at a database whose name contains 'test'");
  const c = new Client({ connectionString: url }); await c.connect();
  await c.query("DROP SCHEMA public CASCADE; CREATE SCHEMA public;");
  await c.query(readFileSync(resolve("../database_DDL.sql"), "utf8"));
  await c.query(readFileSync(resolve("../database_DML.sql"), "utf8"));
  await c.end();
}

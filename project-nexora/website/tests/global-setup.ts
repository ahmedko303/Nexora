// Rebuilds the TEST database from database_DDL.sql once per run (never touches the dev database).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { Client } from "pg";
import { testDbUrl } from "./env";

export default async function setup() {
  const url = testDbUrl();
  if (!/test/i.test(new URL(url).pathname)) throw new Error("Refusing to reset a database whose name does not contain 'test'");
  const c = new Client({ connectionString: url });
  await c.connect();
  await c.query("DROP SCHEMA public CASCADE; CREATE SCHEMA public;");
  await c.query(readFileSync(resolve(__dirname, "../../database_DDL.sql"), "utf8"));
  await c.end();
}

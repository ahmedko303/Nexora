// Applies database_DDL.sql. Usage: npm run db:migrate   |   tsx scripts/migrate.ts --reset
import { connect, read } from "./_db";

async function main() {
  const reset = process.argv.includes("--reset");
  const c = await connect();
  try {
    if (reset) {
      await c.query("DROP SCHEMA public CASCADE; CREATE SCHEMA public;");
      console.log("schema reset");
    }
    const { rows } = await c.query("SELECT to_regclass('public.users') AS t");
    if (rows[0].t) { console.log("schema already present — nothing to do (use --reset to rebuild)"); return; }
    await c.query(read("database_DDL.sql"));
    const t = await c.query("SELECT count(*)::int n FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'");
    console.log(`database_DDL.sql applied: ${t.rows[0].n} tables created`);
  } finally { await c.end(); }
}
main().catch((e) => { console.error(e.message); process.exit(1); });

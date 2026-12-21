// Loads demo data (database_DML.sql). Usage: npm run db:seed
import { connect, read } from "./_db";

async function main() {
  const c = await connect();
  try {
    const { rows } = await c.query("SELECT count(*)::int n FROM users");
    if (rows[0].n > 0) { console.log("database already contains data — run `npm run db:reset` to start from scratch"); return; }
    const res = await c.query(read("database_DML.sql"));
    const last = Array.isArray(res) ? res[res.length - 1] : res;
    console.log("database_DML.sql applied:", last.rows?.[0] ?? "ok");
  } finally { await c.end(); }
}
main().catch((e) => { console.error("seed failed:", e.message, e.where ? "\n" + e.where : ""); process.exit(1); });

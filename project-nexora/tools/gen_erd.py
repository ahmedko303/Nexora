#!/usr/bin/env python3
"""Generates docs/erd.mmd and docs/schema-reference.md FROM THE LIVE DATABASE so the diagram always matches the implementation.
Usage: python3 tools/gen_erd.py   (reads DATABASE_URL or the default dev URL)"""
import os, psycopg2
URL = os.environ.get("DATABASE_URL", "postgresql://nexora:nexora_dev_pw@localhost:5432/nexora")
c = psycopg2.connect(URL); cur = c.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1")
tables = [r[0] for r in cur.fetchall()]
cur.execute("""SELECT table_name, column_name, data_type, udt_name, is_nullable, column_default, character_maximum_length, numeric_precision, numeric_scale, is_identity
               FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name, ordinal_position""")
cols = {}
for t, n, dt, udt, nul, dflt, ml, np_, ns, ident in cur.fetchall():
    ty = {"character varying": f"varchar({ml})" if ml else "varchar", "character": f"char({ml})", "numeric": f"numeric({np_},{ns})", "timestamp with time zone": "timestamptz", "USER-DEFINED": udt, "bigint": "bigint", "integer": "int", "boolean": "boolean", "text": "text", "jsonb": "jsonb", "date": "date"}.get(dt, dt)
    cols.setdefault(t, []).append(dict(name=n, type=ty, nullable=nul == "YES", default=dflt, identity=ident == "YES"))
cur.execute("""SELECT c.conrelid::regclass::text, c.conname, c.contype, pg_get_constraintdef(c.oid), c.conkey, c.confrelid::regclass::text, c.confkey, c.confdeltype
               FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' ORDER BY 1, 3, 2""")
cons = cur.fetchall()
cur.execute("SELECT c.oid::regclass::text, a.attnum, a.attname FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND a.attnum>0 AND NOT a.attisdropped")
attn = {(t, n): a for t, n, a in cur.fetchall()}
def names(t, nums): return [attn[(t, n)] for n in nums]
pk, uq, fks, checks = {}, {}, [], {}
for t, name, typ, defn, ck, ft, fk, delt in cons:
    if typ == "p": pk[t] = names(t, ck)
    elif typ == "u": uq.setdefault(t, []).append(names(t, ck))
    elif typ == "f": fks.append((t, names(t, ck), ft, names(ft, fk), {"a": "NO ACTION", "r": "RESTRICT", "c": "CASCADE", "n": "SET NULL", "d": "SET DEFAULT"}[delt]))
    elif typ == "c": checks.setdefault(t, []).append((name, defn))
cur.execute("SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY 1,2")
idx = cur.fetchall()
# unique indexes created with CREATE UNIQUE INDEX (not constraints) also make a FK one-to-one
uniq_idx = {}
for t, n, d in idx:
    if "UNIQUE" in d and "WHERE" not in d and "lower(" not in d and not n.endswith("_pkey"):
        cols_ = d.split("(", 1)[1].rsplit(")", 1)[0].replace(" ", "").split(",")
        uniq_idx.setdefault(t, []).append(cols_)
cur.execute("""SELECT event_object_table, trigger_name, action_timing, string_agg(event_manipulation, ' OR ' ORDER BY event_manipulation), action_statement
               FROM information_schema.triggers WHERE trigger_schema='public' GROUP BY 1,2,3,5 ORDER BY 1,2""")
trig = cur.fetchall()

# ---------------- mermaid
L = ["erDiagram"]
fkcols = {(t, col) for t, cs, *_ in fks for col in cs}
for t in tables:
    L.append(f"  {t} {{")
    for col in cols[t]:
        flags = []
        if col["name"] in pk.get(t, []): flags.append("PK")
        if (t, col["name"]) in fkcols: flags.append("FK")
        if any(u == [col["name"]] for u in uq.get(t, [])) or any(u == [col["name"]] for u in uniq_idx.get(t, [])): flags.append("UK")
        ty = col["type"].replace("(", "_").replace(")", "").replace(",", "_")
        L.append(f"    {ty} {col['name']}" + (f" {','.join(flags)}" if flags else ""))
    L.append("  }")
for t, cs, ft, fcs, delt in fks:
    nullable = any(c_["nullable"] for c_ in cols[t] if c_["name"] in cs)
    one = (pk.get(t) == cs) or (cs in uq.get(t, [])) or (cs in uniq_idx.get(t, []))
    parent = "|o" if nullable else "||"
    child = "o|" if one else "o{"
    L.append(f"  {ft} {parent}--{child} {t} : \"{'_'.join(cs)}\"")
open("../docs/erd.mmd", "w").write("\n".join(L) + "\n")

# ---------------- schema reference (markdown)
M = ["# Relational schema reference (generated from the live database)\n", f"{len(tables)} tables · {len(fks)} foreign keys · {sum(len(v) for v in checks.values())} CHECK constraints · {len(trig)} triggers · {len(idx)} indexes\n"]
for t in tables:
    M.append(f"\n## `{t}`\n")
    M.append("| Column | Type | Null | Default | Keys |\n|---|---|---|---|---|")
    for col in cols[t]:
        keys = []
        if col["name"] in pk.get(t, []): keys.append("PK")
        for (tt, cs, ft, fcs, d) in fks:
            if tt == t and col["name"] in cs: keys.append(f"FK → {ft}.{fcs[cs.index(col['name'])]} ({d})")
        if any(u == [col["name"]] for u in uq.get(t, [])): keys.append("UNIQUE")
        dflt = ("identity" if col["identity"] else (col["default"] or "")).replace("|", "\\|")
        M.append(f"| {col['name']} | {col['type']} | {'yes' if col['nullable'] else 'NOT NULL'} | {dflt} | {', '.join(keys)} |")
    if uq.get(t) and any(len(u) > 1 for u in uq[t]): M.append("\nComposite UNIQUE: " + "; ".join("(" + ", ".join(u) + ")" for u in uq[t] if len(u) > 1))
    if checks.get(t):
        M.append("\n**CHECK constraints**\n")
        for n, d in checks[t]: M.append(f"- `{n}`: `{d.replace('CHECK ', '', 1)}`")
    ts = [x for x in trig if x[0] == t]
    if ts:
        M.append("\n**Triggers**\n")
        for _, n, tm, ev, act in ts: M.append(f"- `{n}` — {tm} {ev} → `{act.replace('EXECUTE FUNCTION ', '')}`")
    ix = [x for x in idx if x[0] == t and not x[1].endswith("_pkey")]
    if ix:
        M.append("\n**Indexes**\n")
        for _, n, d in ix: M.append(f"- `{n}`: `{d.split(' ON ', 1)[1]}`")
open("../docs/schema-reference.md", "w").write("\n".join(M) + "\n")
print(f"tables={len(tables)} fks={len(fks)} checks={sum(len(v) for v in checks.values())} triggers={len(trig)} indexes={len(idx)}")

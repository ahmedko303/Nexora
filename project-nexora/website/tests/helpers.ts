import { getPool, query, queryOne } from "@/server/db";
import { hashPassword } from "@/server/auth";
import type { CheckoutInput } from "@/lib/schemas";

let n = 0;
export const uniq = (p = "x") => `${p}${Date.now().toString(36)}${(n++).toString(36)}`;
export const db = () => getPool();
export const sql = (s: string, p: unknown[] = []) => query(s, p);

export async function createUser(role: "customer" | "admin" = "customer", over: Partial<{ email: string; password: string; active: boolean }> = {}) {
  const email = over.email ?? `${uniq("u")}@test.dev`;
  const hash = await hashPassword(over.password ?? "Passw0rd!x");
  const [u] = await query<{ id: number }>("INSERT INTO users (email, password_hash, full_name, role, is_active) VALUES ($1,$2,$3,$4,$5) RETURNING id", [email, hash, "Test User", role, over.active ?? true]);
  return { id: u.id, email };
}

let catId: number | null = null;
export async function category() {
  if (!catId) { const r = await queryOne<{ id: number }>("INSERT INTO categories (name, slug) VALUES ('Test cat','test-cat') ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name RETURNING id"); catId = r!.id; }
  return catId;
}
export async function createProduct(o: { price?: number; stock?: number; threshold?: number; active?: boolean; cost?: number } = {}) {
  const s = uniq("p");
  const [p] = await query<{ id: number }>(
    "INSERT INTO products (sku, slug, name, category_id, price, unit_cost, is_active) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id",
    [s.toUpperCase(), s, `Product ${s}`, await category(), o.price ?? 100, o.cost ?? 40, o.active ?? true]);
  if (o.threshold != null) await query("UPDATE inventory SET reorder_threshold=$2 WHERE product_id=$1", [p.id, o.threshold]);
  if (o.stock) await query("INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note) VALUES ($1,'initial_stock',$2,'test')", [p.id, o.stock]);
  return p.id;
}
export const stockOf = async (id: number) => (await queryOne<{ q: number }>("SELECT quantity_on_hand AS q FROM inventory WHERE product_id=$1", [id]))!.q;
export const count = async (table: string, where = "TRUE", p: unknown[] = []) => (await queryOne<{ n: number }>(`SELECT count(*)::int AS n FROM ${table} WHERE ${where}`, p))!.n;

export const shipping = { recipient: "Test Person", phone: "+20 100 555 0000", addressLine: "1 Test Street", city: "Alexandria", country: "Egypt" };
export const cod = (promoCode?: string): CheckoutInput => ({ shipping, payment: { method: "cash_on_delivery" }, promoCode } as any);
export const card = (number = "4242424242424242", promoCode?: string): CheckoutInput => ({ shipping, payment: { method: "card", cardNumber: number, cardExpiry: "12/35", cardCvc: "123" }, promoCode } as any);

export async function createPromo(o: Partial<{ code: string; type: string; value: number; min: number; max: number | null; perCustomer: number | null; startsOffsetH: number; endsOffsetH: number; active: boolean; cap: number | null }> = {}) {
  const code = (o.code ?? uniq("PR")).toUpperCase();
  await query(
    `INSERT INTO promo_codes (code, discount_type, discount_value, max_discount_amount, min_order_amount, starts_at, expires_at, max_total_uses, max_uses_per_customer, is_active)
     VALUES ($1,$2,$3,$4,$5, now() + ($6 || ' hours')::interval, now() + ($7 || ' hours')::interval, $8, $9, $10)`,
    [code, o.type ?? "percentage", o.value ?? 10, o.cap ?? null, o.min ?? 0, String(o.startsOffsetH ?? -24), String(o.endsOffsetH ?? 24), o.max ?? null, o.perCustomer ?? null, o.active ?? true]);
  return code;
}

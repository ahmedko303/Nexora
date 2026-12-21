import { describe, it, expect } from "vitest";
import { createUser, createProduct, stockOf, count, sql, uniq } from "../helpers";
import { createSupplierOrder, placeSupplierOrder, receiveSupplierOrder, cancelSupplierOrder, getSupplierOrder, adjustStock, inventoryOverview, dashboard, reorderSuggestions, deleteProduct, setProductActive } from "@/server/admin";
import { AppError } from "@/lib/errors";
import { addToCart } from "@/server/cart";
import { placeOrder } from "@/server/checkout";
import { cod } from "../helpers";

const code = async (p: Promise<unknown>) => { try { await p; return null; } catch (e: any) { return e instanceof AppError ? e.code : e.code ?? e.message; } };
async function supplier() { const [s] = await sql("INSERT INTO suppliers (name, email) VALUES ($1,'sup@x.co') RETURNING id", [uniq("Sup")]) as any; return s.id as number; }

describe("supplier orders", () => {
  it("draft -> ordered -> received adds stock exactly once, with ledger entries and updated unit cost", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct({ stock: 2, cost: 40 });
    const { id } = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 25, unitCost: 45.5 }] }, admin.id);
    await placeSupplierOrder(id);
    const r = await receiveSupplierOrder(id, admin.id); expect(r.units).toBe(25);
    expect(await stockOf(p)).toBe(27);
    const [m] = await sql("SELECT movement_type, quantity_change, quantity_after, supplier_order_id FROM inventory_movements WHERE supplier_order_id=$1", [id]) as any[];
    expect(m).toMatchObject({ movement_type: "purchase_receipt", quantity_change: 25, quantity_after: 27 });
    const [{ unit_cost }] = await sql("SELECT unit_cost FROM products WHERE id=$1", [p]) as any; expect(unit_cost).toBe(45.5);
    const so = await getSupplierOrder(id); expect(so.status).toBe("received"); expect(so.receivedBy).toBeTruthy();
  });
  it("receiving twice is rejected and never double-counts stock", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct({ stock: 0 });
    const { id } = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 10, unitCost: 5 }] }, admin.id); await placeSupplierOrder(id);
    await receiveSupplierOrder(id, admin.id);
    expect(await code(receiveSupplierOrder(id, admin.id))).toBe("already_received"); expect(await stockOf(p)).toBe(10);
  });
  it("two admins clicking 'receive' at the same moment: stock increases once", async () => {
    const a1 = await createUser("admin"), a2 = await createUser("admin"); const s = await supplier(); const p = await createProduct({ stock: 1 });
    const { id } = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 7, unitCost: 5 }] }, a1.id); await placeSupplierOrder(id);
    const r = await Promise.allSettled([receiveSupplierOrder(id, a1.id), receiveSupplierOrder(id, a2.id)]);
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(1); expect(await stockOf(p)).toBe(8);
    expect(await count("inventory_movements", "supplier_order_id=$1", [id])).toBe(1);
  });
  it("a draft cannot be received; a cancelled order cannot be received or sent", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct();
    const d = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 3, unitCost: 1 }] }, admin.id);
    expect(await code(receiveSupplierOrder(d.id, admin.id))).toBe("illegal_transition");
    await cancelSupplierOrder(d.id); expect(await code(placeSupplierOrder(d.id))).toBe("illegal_transition"); expect(await code(receiveSupplierOrder(d.id, admin.id))).toBe("illegal_transition");
    expect(await stockOf(p)).toBe(0);
  });
  it("invalid quantities and duplicate products are rejected (DB constraint backs up the validation)", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct();
    await expect(createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 0, unitCost: 5 }] }, admin.id)).rejects.toThrow(/quantity_check/);
    await expect(createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: -2, unitCost: 5 }] }, admin.id)).rejects.toThrow(/quantity_check/);
    expect(await code(createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 1, unitCost: 5 }, { productId: p, quantity: 2, unitCost: 5 }] }, admin.id))).toBe("duplicate_item");
    expect(await count("supplier_orders", "supplier_id=$1", [s])).toBe(0);          // failed creations leave nothing behind
  });
  it("items are frozen once the order is sent (trigger)", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct(); const q = await createProduct();
    const { id } = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 3, unitCost: 1 }] }, admin.id); await placeSupplierOrder(id);
    await expect(sql("INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost) VALUES ($1,$2,1,1)", [id, q])).rejects.toThrow(/only be changed while the supplier order is a draft/);
    await expect(sql("UPDATE supplier_order_items SET quantity=999 WHERE supplier_order_id=$1", [id])).rejects.toThrow(/draft/);
  });
  it("the DB state machine blocks received -> ordered even with raw SQL", async () => {
    const admin = await createUser("admin"); const s = await supplier(); const p = await createProduct();
    const { id } = await createSupplierOrder({ supplierId: s, items: [{ productId: p, quantity: 3, unitCost: 1 }] }, admin.id); await placeSupplierOrder(id); await receiveSupplierOrder(id, admin.id);
    await expect(sql("UPDATE supplier_orders SET status='ordered', received_at=NULL WHERE id=$1", [id])).rejects.toThrow(/Illegal supplier order transition/);
  });
});

describe("inventory management", () => {
  it("adjusts stock up and down with a recorded reason", async () => {
    const admin = await createUser("admin"); const p = await createProduct({ stock: 10 });
    await adjustStock(p, -4, "damaged in transit", admin.id); await adjustStock(p, 2, "found in recount", admin.id);
    expect(await stockOf(p)).toBe(8);
    const m = await sql("SELECT movement_type, quantity_change, note FROM inventory_movements WHERE product_id=$1 AND movement_type='adjustment' ORDER BY id", [p]) as any[];
    expect(m.map((x) => x.quantity_change)).toEqual([-4, 2]); expect(m[0].note).toBe("damaged in transit");
  });
  it("refuses an adjustment that would make stock negative", async () => {
    const admin = await createUser("admin"); const p = await createProduct({ stock: 3 });
    expect(await code(adjustStock(p, -5, "oops", admin.id))).toBe("insufficient_stock"); expect(await stockOf(p)).toBe(3);
  });
  it("flags low and out-of-stock products and suggests a reorder", async () => {
    const p = await createProduct({ stock: 2, threshold: 5 }); const z = await createProduct({ stock: 0, threshold: 3 }); const ok = await createProduct({ stock: 50, threshold: 5 });
    const { rows } = await inventoryOverview({ filter: "low" }); const ids = (rows as any[]).map((r) => r.id);
    expect(ids).toContain(p); expect(ids).not.toContain(ok);
    const out = (await inventoryOverview({ filter: "out" })).rows as any[]; expect(out.map((r) => r.id)).toContain(z);
    expect(((await reorderSuggestions()) as any[]).map((r) => r.productId)).toEqual(expect.arrayContaining([p, z]));
  });
  it("valuation equals stock x cost and stock x price", async () => {
    const p = await createProduct({ stock: 4, cost: 12.5, price: 30 });
    const r = (await inventoryOverview({})).rows as any[]; const row = r.find((x) => x.id === p);
    expect(row.valueAtCost).toBe(50); expect(row.valueAtRetail).toBe(120);
  });
  it("products with order history cannot be deleted, only archived; archiving clears them from carts", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); await addToCart(u.id, p, 1); await placeOrder(u.id, cod());
    expect(await code(deleteProduct(p))).toBe("has_history");
    const u2 = await createUser(); await addToCart(u2.id, p, 1); await setProductActive(p, false);
    expect(await count("cart_items", "product_id=$1", [p])).toBe(0);
    const clean = await createProduct(); expect(await createProductNoHistoryDeletable(clean)).toBe(true);
  });
});
async function createProductNoHistoryDeletable(id: number) { try { await deleteProduct(id); return true; } catch (e: any) { return e.code === "has_history" ? "blocked: " + e.message : e.message; } }

describe("dashboard figures come from real records", () => {
  it("KPIs match direct SQL aggregates", async () => {
    const d = await dashboard(); const k = d.kpis;
    const [x] = await sql(`SELECT (SELECT count(*)::int FROM orders WHERE status<>'cancelled') o, (SELECT count(*)::int FROM users WHERE role='customer') c,
      (SELECT COALESCE(SUM(o.total),0) FROM orders o WHERE o.status<>'cancelled' AND EXISTS (SELECT 1 FROM payments p WHERE p.order_id=o.id AND p.status='paid')) rev,
      (SELECT count(*)::int FROM supplier_orders WHERE status IN ('draft','ordered')) pso`) as any[];
    expect(k.orders).toBe(x.o); expect(k.customers).toBe(x.c); expect(k.revenue).toBeCloseTo(x.rev, 2); expect(k.pendingSupplierOrders).toBe(x.pso);
  });
});

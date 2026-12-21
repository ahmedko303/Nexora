import { describe, it, expect } from "vitest";
import { sql, createUser, createProduct, createPromo, stockOf, uniq, category } from "../helpers";
import { placeOrder } from "@/server/checkout";
import { addToCart } from "@/server/cart";
import { cod } from "../helpers";

const rejects = (p: Promise<unknown>, re: RegExp) => expect(p).rejects.toThrow(re);

describe("database constraints (enforced by PostgreSQL itself)", () => {
  it("rejects negative prices", async () => rejects(sql("INSERT INTO products (sku, slug, name, category_id, price) VALUES ('NEG-1','neg-1','Neg',$1,-1)", [await category()]), /products_price_check/));
  it("rejects negative unit cost", async () => rejects(sql("INSERT INTO products (sku, slug, name, category_id, price, unit_cost) VALUES ('NEG-2','neg-2','Neg',$1,1,-5)", [await category()]), /unit_cost_check/));
  it("rejects duplicate SKUs", async () => { const id = await createProduct(); const [{ sku }] = await sql("SELECT sku FROM products WHERE id=$1", [id]) as any; await rejects(sql("INSERT INTO products (sku, slug, name, category_id, price) VALUES ($1,'other-slug','Xy',$2,1)", [sku, await category()]), /products_sku_key/); });
  it("rejects duplicate emails regardless of case", async () => { const u = await createUser(); await rejects(createUser("customer", { email: u.email.toUpperCase() }), /users_email_lower_uq/); });
  it("rejects malformed emails", async () => rejects(sql("INSERT INTO users (email, password_hash, full_name) VALUES ('not-an-email','x','Some One')"), /users_email_format/));
  it("rejects duplicate promo codes", async () => { const c = await createPromo(); await rejects(createPromo({ code: c }), /promo_codes_code_uq/); });
  it("rejects percentage discounts above 100", async () => rejects(createPromo({ type: "percentage", value: 150 }), /promo_percentage_range/));
  it("rejects zero/negative discount values", async () => rejects(createPromo({ value: 0 }), /discount_value_check/));
  it("rejects promo windows that end before they start", async () => rejects(createPromo({ startsOffsetH: 10, endsOffsetH: 5 }), /promo_window_valid/));
  it("rejects negative reorder thresholds", async () => { const id = await createProduct(); await rejects(sql("UPDATE inventory SET reorder_threshold=-1 WHERE product_id=$1", [id]), /reorder_threshold_check/); });
  it("rejects supplier order items with zero or negative quantity", async () => {
    const [s] = await sql("INSERT INTO suppliers (name, email) VALUES ($1,'s@x.co') RETURNING id", [uniq("S")]) as any;
    const [so] = await sql("INSERT INTO supplier_orders (supplier_id) VALUES ($1) RETURNING id", [s.id]) as any; const p = await createProduct();
    await rejects(sql("INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost) VALUES ($1,$2,0,5)", [so.id, p]), /quantity_check/);
    await rejects(sql("INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost) VALUES ($1,$2,-4,5)", [so.id, p]), /quantity_check/);
  });
  it("rejects cart quantities outside 1..99", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); const [c] = await sql("INSERT INTO carts (user_id) VALUES ($1) RETURNING id", [u.id]) as any;
    await rejects(sql("INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ($1,$2,0)", [c.id, p]), /quantity_check/);
    await rejects(sql("INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ($1,$2,100)", [c.id, p]), /quantity_check/);
  });
  it("admins cannot own carts or orders (trigger)", async () => { const a = await createUser("admin"); await rejects(sql("INSERT INTO carts (user_id) VALUES ($1)", [a.id]), /Only customer accounts/); });
});

describe("stock integrity", () => {
  it("negative stock is impossible via the ledger", async () => {
    const p = await createProduct({ stock: 3 });
    await rejects(sql("INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note) VALUES ($1,'adjustment',-4,'too many')", [p]), /inventory_quantity_on_hand_check/);
    expect(await stockOf(p)).toBe(3);
  });
  it("stock cannot be edited directly, only through movements", async () => {
    const p = await createProduct({ stock: 3 });
    await rejects(sql("UPDATE inventory SET quantity_on_hand = 999 WHERE product_id=$1", [p]), /only change through inventory_movements/);
    expect(await stockOf(p)).toBe(3);
  });
  it("movement sign must match the type (a sale cannot add stock)", async () => {
    const p = await createProduct({ stock: 3 });
    await rejects(sql("INSERT INTO inventory_movements (product_id, movement_type, quantity_change) VALUES ($1,'sale',2)", [p]), /movement_sign_matches_type/);
  });
  it("adjustments require a reason", async () => { const p = await createProduct({ stock: 3 }); await rejects(sql("INSERT INTO inventory_movements (product_id, movement_type, quantity_change) VALUES ($1,'adjustment',1)", [p]), /adjustment_needs_note/); });
  it("the ledger is immutable", async () => {
    const p = await createProduct({ stock: 3 });
    await rejects(sql("UPDATE inventory_movements SET quantity_change=50 WHERE product_id=$1", [p]), /immutable/);
    await rejects(sql("DELETE FROM inventory_movements WHERE product_id=$1", [p]), /immutable/);
  });
  it("quantity_on_hand always equals the sum of the ledger", async () => {
    const bad = await sql("SELECT i.product_id FROM inventory i WHERE i.quantity_on_hand <> COALESCE((SELECT SUM(quantity_change) FROM inventory_movements m WHERE m.product_id=i.product_id),0)");
    expect(bad).toHaveLength(0);
  });
});

describe("order history is protected", () => {
  async function placed() {
    const u = await createUser(); const p = await createProduct({ stock: 5, price: 60 });
    await addToCart(u.id, p, 2); const o = await placeOrder(u.id, cod()); return { u, p, o };
  }
  it("order lines are immutable snapshots", async () => { const { o } = await placed(); await rejects(sql("UPDATE order_items SET unit_price=1 WHERE order_id=$1", [o.orderId]), /immutable/); });
  it("orders, lines and payments cannot be deleted", async () => {
    const { o } = await placed();
    await rejects(sql("DELETE FROM orders WHERE id=$1", [o.orderId]), /immutable|violates foreign key/);
    await rejects(sql("DELETE FROM order_items WHERE order_id=$1", [o.orderId]), /immutable/);
    await rejects(sql("DELETE FROM payments WHERE order_id=$1", [o.orderId]), /immutable/);
  });
  it("a product with order history cannot be deleted (FK RESTRICT)", async () => { const { p } = await placed(); await rejects(sql("DELETE FROM products WHERE id=$1", [p]), /foreign key|violates/); });
  it("order totals must add up (CHECK)", async () => {
    const { o } = await placed();
    await rejects(sql("UPDATE orders SET total = total - 1 WHERE id=$1", [o.orderId]), /orders_total_arithmetic|cannot be changed/);
  });
  it("order amounts and owner cannot change after placement", async () => {
    const { o } = await placed(); const other = await createUser();
    await rejects(sql("UPDATE orders SET user_id=$2 WHERE id=$1", [o.orderId, other.id]), /cannot be changed after placement/);
  });
  it("order status follows the state machine", async () => {
    const { o } = await placed();            // COD => processing
    await rejects(sql("UPDATE orders SET status='delivered' WHERE id=$1", [o.orderId]), /Illegal order status transition/);
    await sql("UPDATE orders SET status='shipped' WHERE id=$1", [o.orderId]);
    await sql("UPDATE orders SET status='delivered' WHERE id=$1", [o.orderId]);
    await rejects(sql("UPDATE orders SET status='cancelled' WHERE id=$1", [o.orderId]), /Illegal order status transition/);
  });
  it("every status change is written to the history automatically", async () => {
    const { o } = await placed();
    const h = await sql("SELECT from_status, to_status FROM order_status_history WHERE order_id=$1 ORDER BY id", [o.orderId]) as any[];
    expect(h.map((x) => x.to_status)).toEqual(["pending", "processing"]);
    expect(h[0].from_status).toBeNull();
  });
  it("a refunded payment must have been paid first", async () => {
    const { o } = await placed();             // COD payment is pending
    await rejects(sql("UPDATE payments SET status='refunded' WHERE order_id=$1", [o.orderId]), /Illegal payment status transition|payments_paid_at_consistency/);
  });
});

describe("promo redemption trigger (last line of defence)", () => {
  it("blocks redemptions beyond the total limit even if the app forgot to check", async () => {
    const code = await createPromo({ max: 1 }); const [pc] = await sql("SELECT id FROM promo_codes WHERE code=$1", [code]) as any;
    const mk = async () => { const u = await createUser(); const p = await createProduct({ stock: 3, price: 100 }); await addToCart(u.id, p, 1); return { u, o: await placeOrder(u.id, cod()) }; };
    const a = await mk(), b = await mk();
    await sql("UPDATE orders SET promo_code_id=NULL WHERE false");
    const ins = (x: any) => sql("INSERT INTO promo_redemptions (promo_code_id, user_id, order_id, discount_amount) VALUES ($1,$2,$3,1)", [pc.id, x.u.id, x.o.orderId]);
    await ins(a);
    await rejects(ins(b), /reached its usage limit/);
  });
});

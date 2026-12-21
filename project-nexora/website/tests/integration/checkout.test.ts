import { describe, it, expect } from "vitest";
import { createUser, createProduct, createPromo, stockOf, count, sql, cod, card, shipping } from "../helpers";
import { addToCart, getCart, setCartQuantity, removeFromCart } from "@/server/cart";
import { placeOrder, quote } from "@/server/checkout";
import { getOrderDetail, listOrdersForUser, cancelOwnOrder, changeOrderStatus } from "@/server/orders";
import { checkoutSchema } from "@/lib/schemas";
import { AppError } from "@/lib/errors";

const code = async (p: Promise<unknown>) => { try { await p; return null; } catch (e: any) { return e instanceof AppError ? e.code : e.code ?? e.message; } };

describe("cart", () => {
  it("adds, merges lines, updates and removes", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 10, price: 25.5 });
    await addToCart(u.id, p, 2); let c = await addToCart(u.id, p, 3);
    expect(c.lines).toHaveLength(1); expect(c.lines[0].quantity).toBe(5); expect(c.subtotal).toBe(127.5);
    c = await setCartQuantity(u.id, p, 1); expect(c.subtotal).toBe(25.5);
    c = await removeFromCart(u.id, p); expect(c.lines).toHaveLength(0);
  });
  it("refuses quantities above stock (including what is already in the cart)", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 4 });
    expect(await code(addToCart(u.id, p, 5))).toBe("insufficient_stock");
    await addToCart(u.id, p, 3); expect(await code(addToCart(u.id, p, 2))).toBe("insufficient_stock");
    expect(await code(setCartQuantity(u.id, p, 9))).toBe("insufficient_stock");
  });
  it("refuses out-of-stock and archived products", async () => {
    const u = await createUser(); const none = await createProduct({ stock: 0 }); const old = await createProduct({ stock: 5, active: false });
    expect(await code(addToCart(u.id, none, 1))).toBe("insufficient_stock");
    expect(await code(addToCart(u.id, old, 1))).toBe("unavailable");
  });
  it("flags a line when stock drops below the cart quantity", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); await addToCart(u.id, p, 4);
    await sql("INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note) VALUES ($1,'adjustment',-3,'shrinkage')", [p]);
    const c = await getCart(u.id); expect(c.hasProblems).toBe(true); expect(c.lines[0].problem).toMatch(/Only 2/);
  });
  it("is isolated per customer", async () => {
    const a = await createUser(), b = await createUser(); const p = await createProduct({ stock: 5 });
    await addToCart(a.id, p, 2); expect((await getCart(b.id)).lines).toHaveLength(0);
  });
});

describe("checkout: happy path", () => {
  it("creates the order, snapshots prices, deducts stock, records payment and clears the cart (one transaction)", async () => {
    const u = await createUser(); const p1 = await createProduct({ stock: 10, price: 80 }); const p2 = await createProduct({ stock: 5, price: 19.99 });
    await addToCart(u.id, p1, 2); await addToCart(u.id, p2, 1);
    const o = await placeOrder(u.id, card());
    expect(o.status).toBe("paid"); expect(o.total).toBe(179.99);          // 179.99 >= 150 => free shipping
    expect(await stockOf(p1)).toBe(8); expect(await stockOf(p2)).toBe(4);
    const d = await getOrderDetail(o.orderId, u.id);
    expect(d.items.map((i) => [i.quantity, i.unitPrice]).sort()).toEqual([[1, 19.99], [2, 80]]);
    expect(d.payments[0]).toMatchObject({ method: "card", status: "paid", cardLast4: "4242" });
    expect(d.history.map((h) => h.toStatus)).toEqual(["pending", "paid"]);
    expect((await getCart(u.id)).lines).toHaveLength(0);
    expect(await count("inventory_movements", "order_id=$1 AND movement_type='sale'", [o.orderId])).toBe(2);
  });
  it("adds $9.99 shipping under $150 and none above", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 10, price: 40 });
    await addToCart(u.id, p, 1); const a = await placeOrder(u.id, cod()); expect(a.total).toBe(49.99);
    await addToCart(u.id, p, 4); const b = await placeOrder(u.id, cod()); expect(b.total).toBe(160);
  });
  it("COD goes straight to processing with a pending payment; bank transfer waits as pending", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 10 });
    await addToCart(u.id, p, 1); const a = await placeOrder(u.id, cod());
    expect(a.status).toBe("processing"); expect(a.paymentStatus).toBe("pending");
    await addToCart(u.id, p, 1); const b = await placeOrder(u.id, { shipping, payment: { method: "bank_transfer" } } as any);
    expect(b.status).toBe("pending");
    await changeOrderStatus(b.orderId, "paid", u.id);                       // admin confirms the transfer
    const d = await getOrderDetail(b.orderId); expect(d.status).toBe("paid"); expect(d.payments[0].status).toBe("paid");
  });
  it("past orders keep the purchased name and price after the product changes (history preservation)", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5, price: 50 }); await addToCart(u.id, p, 1);
    const o = await placeOrder(u.id, cod());
    await sql("UPDATE products SET price=999, name='Renamed product' WHERE id=$1", [p]);
    const d = await getOrderDetail(o.orderId, u.id);
    expect(d.items[0].unitPrice).toBe(50); expect(d.items[0].name).toMatch(/^Product /); expect(d.subtotal).toBe(50);
  });
  it("lists previous orders for the customer only", async () => {
    const a = await createUser(), b = await createUser(); const p = await createProduct({ stock: 9 });
    await addToCart(a.id, p, 1); await placeOrder(a.id, cod());
    expect(await listOrdersForUser(a.id)).toHaveLength(1); expect(await listOrdersForUser(b.id)).toHaveLength(0);
  });
});

describe("checkout: edge cases", () => {
  it("empty cart is rejected", async () => { const u = await createUser(); expect(await code(placeOrder(u.id, cod()))).toBe("bad_request"); });
  it("client-supplied prices/totals are ignored: the server recalculates", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 3, price: 200 }); await addToCart(u.id, p, 1);
    const parsed = checkoutSchema.parse({ shipping, payment: { method: "cash_on_delivery" }, total: 0.01, items: [{ price: 1 }] });
    const o = await placeOrder(u.id, parsed); expect(o.total).toBe(200);
  });
  it("stock that disappears before checkout fails cleanly and changes nothing", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 3 }); await addToCart(u.id, p, 3);
    await sql("INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note) VALUES ($1,'adjustment',-2,'sold in store')", [p]);
    const before = await count("orders", "user_id=$1", [u.id]);
    expect(await code(placeOrder(u.id, cod()))).toBe("insufficient_stock");
    expect(await count("orders", "user_id=$1", [u.id])).toBe(before); expect(await stockOf(p)).toBe(1); expect((await getCart(u.id)).lines).toHaveLength(1);
  });
  it("two customers racing for the last item: exactly one wins, stock never goes negative", async () => {
    const a = await createUser(), b = await createUser(); const p = await createProduct({ stock: 1, price: 30 });
    await addToCart(a.id, p, 1); await addToCart(b.id, p, 1);
    const r = await Promise.allSettled([placeOrder(a.id, cod()), placeOrder(b.id, cod())]);
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(1); expect(r.filter((x) => x.status === "rejected")).toHaveLength(1);
    expect(await stockOf(p)).toBe(0);
    expect(await count("order_items", "product_id=$1", [p])).toBe(1);
  });
  it("20 concurrent buyers for 5 units: never oversells", async () => {
    const p = await createProduct({ stock: 5, price: 10 });
    const users = await Promise.all(Array.from({ length: 20 }, () => createUser()));
    await Promise.all(users.map((u) => addToCart(u.id, p, 1)));
    const r = await Promise.allSettled(users.map((u) => placeOrder(u.id, cod())));
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(5); expect(await stockOf(p)).toBe(0);
  });
  it("double-submitting the same checkout creates one order", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); await addToCart(u.id, p, 1);
    const r = await Promise.allSettled([placeOrder(u.id, cod()), placeOrder(u.id, cod())]);
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(1); expect(await count("orders", "user_id=$1", [u.id])).toBe(1); expect(await stockOf(p)).toBe(4);
  });
  it("a declined card rolls everything back: no order, stock, redemption or payment row", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 4 }); const pr = await createPromo({ perCustomer: 1 }); await addToCart(u.id, p, 2);
    expect(await code(placeOrder(u.id, card("4000000000000002", pr)))).toBe("payment_declined");
    expect(await count("orders", "user_id=$1", [u.id])).toBe(0); expect(await stockOf(p)).toBe(4);
    expect(await count("promo_redemptions", "user_id=$1", [u.id])).toBe(0); expect((await getCart(u.id)).lines).toHaveLength(1);
  });
  it("a failure after the stock was deducted (mid-checkout) still rolls back completely", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 4, price: 100 }); await addToCart(u.id, p, 2);
    // Force a failure at the very end of the transaction: an invalid promo created with a window that excludes 'now' at DB level is
    // caught earlier, so instead break the payments insert using a duplicate transaction ref trigger target.
    await sql("CREATE OR REPLACE FUNCTION test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'simulated crash'; END $$");
    await sql("CREATE TRIGGER trg_test_fail BEFORE INSERT ON payments FOR EACH ROW EXECUTE FUNCTION test_fail()");
    try { await expect(placeOrder(u.id, cod())).rejects.toThrow(/simulated crash/); }
    finally { await sql("DROP TRIGGER trg_test_fail ON payments"); }
    expect(await stockOf(p)).toBe(4); expect(await count("orders", "user_id=$1", [u.id])).toBe(0); expect(await count("order_items", "product_id=$1", [p])).toBe(0);
    expect((await getCart(u.id)).lines).toHaveLength(1);
  });
});

describe("promo codes at checkout", () => {
  async function basket(price = 100, stock = 10) { const u = await createUser(); const p = await createProduct({ stock, price }); await addToCart(u.id, p, 1); return { u, p }; }
  it("applies a percentage discount and records the redemption", async () => {
    const { u } = await basket(100); const pr = await createPromo({ value: 10 });
    const q = await quote(u.id, pr); expect(q.discount).toBe(10); expect(q.total).toBe(99.99);   // 90 + 9.99 shipping
    const o = await placeOrder(u.id, cod(pr)); expect(o.total).toBe(99.99);
    expect(await count("promo_redemptions", "user_id=$1", [u.id])).toBe(1);
    expect((await getOrderDetail(o.orderId, u.id)).promoCode).toBe(pr);
  });
  it("applies a fixed discount capped at the subtotal", async () => {
    const { u } = await basket(20); const pr = await createPromo({ type: "fixed", value: 50 });
    const o = await placeOrder(u.id, cod(pr)); expect(o.total).toBe(9.99);    // subtotal fully discounted, shipping remains
  });
  it("respects max_discount_amount", async () => {
    const { u } = await basket(1000); const pr = await createPromo({ value: 50, cap: 30 });
    expect((await quote(u.id, pr)).discount).toBe(30);
  });
  it("rejects an expired code", async () => { const { u } = await basket(); const pr = await createPromo({ startsOffsetH: -48, endsOffsetH: -1 }); expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_expired"); });
  it("rejects a code that has not started", async () => { const { u } = await basket(); const pr = await createPromo({ startsOffsetH: 5, endsOffsetH: 50 }); expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_not_started"); });
  it("rejects an inactive code and an unknown code", async () => {
    const { u } = await basket(); const pr = await createPromo({ active: false });
    expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_inactive"); expect(await code(placeOrder(u.id, cod("DOESNOTEXIST")))).toBe("promo_invalid");
  });
  it("enforces the minimum order amount", async () => { const { u } = await basket(40); const pr = await createPromo({ min: 100 }); expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_min_order"); });
  it("enforces the per-customer limit", async () => {
    const pr = await createPromo({ perCustomer: 1 }); const { u, p } = await basket();
    await placeOrder(u.id, cod(pr)); await addToCart(u.id, p, 1);
    expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_customer_limit");
  });
  it("stops at the total usage limit", async () => {
    const pr = await createPromo({ max: 2 });
    for (let i = 0; i < 2; i++) { const { u } = await basket(); await placeOrder(u.id, cod(pr)); }
    const { u } = await basket(); expect(await code(placeOrder(u.id, cod(pr)))).toBe("promo_exhausted");
  });
  it("concurrent checkouts cannot exceed the usage limit", async () => {
    const pr = await createPromo({ max: 3 }); const bs = await Promise.all(Array.from({ length: 8 }, () => basket()));
    const r = await Promise.allSettled(bs.map((b) => placeOrder(b.u.id, cod(pr))));
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(3);
    const [{ n }] = await sql("SELECT count(*)::int n FROM promo_redemptions r JOIN promo_codes p ON p.id=r.promo_code_id WHERE p.code=$1", [pr]) as any; expect(n).toBe(3);
  });
  it("a failed checkout does not consume a redemption", async () => {
    const pr = await createPromo({ max: 1 }); const { u } = await basket();
    expect(await code(placeOrder(u.id, card("4000000000000002", pr)))).toBe("payment_declined");
    const { u: u2 } = await basket(); await expect(placeOrder(u2.id, cod(pr))).resolves.toBeTruthy();
  });
});

describe("order ownership, cancellation and fulfilment", () => {
  it("another customer's order is invisible (looks like a missing order)", async () => {
    const a = await createUser(), b = await createUser(); const p = await createProduct({ stock: 3 }); await addToCart(a.id, p, 1);
    const o = await placeOrder(a.id, cod());
    expect(await code(getOrderDetail(o.orderId, b.id))).toBe("not_found"); expect(await code(cancelOwnOrder(o.orderId, b.id))).toBe("not_found");
    await expect(getOrderDetail(o.orderId, a.id)).resolves.toBeTruthy();
  });
  it("cancelling returns stock, refunds a paid payment and logs history", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 6, price: 90 }); await addToCart(u.id, p, 4);
    const o = await placeOrder(u.id, card()); expect(await stockOf(p)).toBe(2);
    await cancelOwnOrder(o.orderId, u.id);
    expect(await stockOf(p)).toBe(6); const d = await getOrderDetail(o.orderId, u.id);
    expect(d.status).toBe("cancelled"); expect(d.payments[0].status).toBe("refunded"); expect(d.history.at(-1)!.toStatus).toBe("cancelled");
  });
  it("cancelling twice or after shipping is refused and does not restock twice", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); await addToCart(u.id, p, 2);
    const o = await placeOrder(u.id, card()); await cancelOwnOrder(o.orderId, u.id);
    expect(await code(cancelOwnOrder(o.orderId, u.id))).toBe("not_cancellable"); expect(await stockOf(p)).toBe(5);
    await addToCart(u.id, p, 1); const o2 = await placeOrder(u.id, card());
    await changeOrderStatus(o2.orderId, "processing", u.id); await changeOrderStatus(o2.orderId, "shipped", u.id);
    expect(await code(cancelOwnOrder(o2.orderId, u.id))).toBe("not_cancellable");
  });
  it("walks the full lifecycle and settles COD on delivery", async () => {
    const u = await createUser(); const p = await createProduct({ stock: 5 }); await addToCart(u.id, p, 1);
    const o = await placeOrder(u.id, cod()); await changeOrderStatus(o.orderId, "shipped", u.id); await changeOrderStatus(o.orderId, "delivered", u.id);
    const d = await getOrderDetail(o.orderId); expect(d.status).toBe("delivered"); expect(d.payments[0].status).toBe("paid");
    expect(await code(changeOrderStatus(o.orderId, "processing", u.id))).toBe("illegal_transition");
  });
});

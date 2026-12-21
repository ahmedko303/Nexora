import { test, expect, request as pwRequest, APIRequestContext } from "@playwright/test";

const shipping = { recipient: "E2E Buyer", phone: "+20 100 555 0000", addressLine: "5 Test Road", city: "Alexandria", country: "Egypt" };
const uid = () => Math.random().toString(36).slice(2, 8);
const login = async (baseURL: string, email: string, password: string) => { const c = await pwRequest.newContext({ baseURL }); expect((await c.post("/api/auth/login", { data: { email, password } })).status()).toBe(200); return c; };

test.describe("authorization", () => {
  const adminGets = ["/api/admin/dashboard", "/api/admin/products", "/api/admin/inventory", "/api/admin/suppliers", "/api/admin/supplier-orders", "/api/admin/promos", "/api/admin/orders", "/api/admin/reports", "/api/admin/customers", "/api/admin/categories"];
  test("anonymous users get 401 on every protected API", async ({ baseURL }) => {
    const ctx = await pwRequest.newContext({ baseURL });
    for (const u of ["/api/cart", "/api/orders", "/api/me", ...adminGets]) expect((await ctx.get(u)).status(), u).toBe(401);
  });
  test("customers get 403 on every admin API (reads and writes)", async ({ baseURL }) => {
    const c = await login(baseURL!, "customer@nexora.test", "Customer#12345");
    for (const u of adminGets) expect((await c.get(u)).status(), u).toBe(403);
    expect((await c.post("/api/admin/products", { data: {} })).status()).toBe(403);
    expect((await c.post("/api/admin/promos", { data: {} })).status()).toBe(403);
    expect((await c.post("/api/admin/inventory/adjust", { data: { productId: 1, quantityChange: 100, note: "free stock" } })).status()).toBe(403);
    expect((await c.post("/api/admin/supplier-orders/1/receive", { data: {} })).status()).toBe(403);
    expect((await c.patch("/api/admin/orders/1", { data: { status: "delivered" } })).status()).toBe(403);
  });
  test("admin pages redirect non-admins; admins cannot shop", async ({ baseURL }) => {
    const anon = await pwRequest.newContext({ baseURL });
    expect((await anon.get("/admin", { maxRedirects: 0 })).status()).toBe(307);
    const c = await login(baseURL!, "customer@nexora.test", "Customer#12345");
    const r = await c.get("/admin", { maxRedirects: 0 }); expect(r.status()).toBe(307); expect(r.headers()["location"]).toMatch(/\/$/);
    const a = await login(baseURL!, "admin@nexora.test", "Admin#12345");
    expect((await a.get("/admin")).status()).toBe(200);
    expect((await a.post("/api/cart/items", { data: { productId: 1, quantity: 1 } })).status()).toBe(403);
  });
  test("API responses never leak password hashes", async ({ baseURL }) => {
    const a = await login(baseURL!, "admin@nexora.test", "Admin#12345");
    for (const u of ["/api/me", "/api/admin/customers", "/api/admin/dashboard"]) expect(await (await a.get(u)).text(), u).not.toMatch(/\$2[aby]\$|password/i);
  });
});

test.describe("admin: catalogue, inventory, suppliers, promos, reports", () => {
  let admin: APIRequestContext;
  test.beforeAll(async ({ baseURL }) => { admin = await login(baseURL!, "admin@nexora.test", "Admin#12345"); });

  test("product lifecycle: validate, create, edit, archive, restore, delete rules", async ({ baseURL }) => {
    const cats = (await (await admin.get("/api/admin/categories")).json()).categories; const categoryId = cats[0].id;
    const base = { sku: `E2E-${uid()}`.toUpperCase(), name: `E2E Gadget ${uid()}`, description: "Created by the e2e suite", categoryId, price: 59.9, unitCost: 30, reorderThreshold: 3, reorderQuantity: 12, specs: { Colour: "Black" } };
    expect((await admin.post("/api/admin/products", { data: { ...base, price: -5 } })).status()).toBe(422);
    expect((await admin.post("/api/admin/products", { data: { ...base, sku: "!!" } })).status()).toBe(422);
    const created = await admin.post("/api/admin/products", { data: base }); expect(created.status()).toBe(200); const { id, slug } = await created.json();
    expect((await admin.post("/api/admin/products", { data: { ...base, name: "Other name" } })).status()).toBe(409);            // duplicate SKU
    expect((await admin.put(`/api/admin/products/${id}`, { data: { ...base, price: 64.5 } })).status()).toBe(200);
    const pub = await pwRequest.newContext({ baseURL }); expect((await (await pub.get(`/api/products/${slug}`)).json()).price).toBe(64.5);

    // stock adjust + ledger
    expect((await admin.post("/api/admin/inventory/adjust", { data: { productId: id, quantityChange: 10, note: "initial count" } })).status()).toBe(200);
    expect((await admin.post("/api/admin/inventory/adjust", { data: { productId: id, quantityChange: -11, note: "too many" } })).status()).toBe(409);
    expect((await admin.post("/api/admin/inventory/adjust", { data: { productId: id, quantityChange: 0, note: "nothing" } })).status()).toBe(422);
    const mv = await (await admin.get(`/api/admin/inventory/movements?productId=${id}`)).json(); expect(mv.movements).toHaveLength(1); expect(mv.movements[0].after).toBe(10);

    // archive hides it from the store, restore shows it again
    expect((await admin.patch(`/api/admin/products/${id}`, { data: { isActive: false } })).status()).toBe(200);
    expect((await pub.get(`/api/products/${slug}`)).status()).toBe(404);
    expect((await (await pub.get(`/api/products?q=${base.sku}`)).json()).total).toBe(0);
    expect((await admin.patch(`/api/admin/products/${id}`, { data: { isActive: true } })).status()).toBe(200);
    expect((await pub.get(`/api/products/${slug}`)).status()).toBe(200);
    // has stock movement history => cannot be hard-deleted
    expect((await admin.delete(`/api/admin/products/${id}`)).status()).toBe(409);
  });

  test("a product that appears in historical orders cannot be deleted", async ({ baseURL }) => {
    const sold = (await (await admin.get("/api/admin/products?q=Vector")).json()).rows[0];
    expect(sold.hasOrders).toBe(true);
    const r = await admin.delete(`/api/admin/products/${sold.id}`); expect(r.status()).toBe(409); expect((await r.json()).code).toBe("has_history");
  });

  test("supplier purchase order: create -> send -> receive (once) -> stock and reports update", async ({ baseURL }) => {
    const sup = await admin.post("/api/admin/suppliers", { data: { name: `E2E Supplier ${uid()}`, email: "orders@e2e-supplier.test", leadTimeDays: 5 } }); expect(sup.status()).toBe(200); const supplierId = (await sup.json()).id;
    expect((await admin.post("/api/admin/suppliers", { data: { name: "x", email: "bad" } })).status()).toBe(422);
    const product = (await (await admin.get("/api/admin/products?q=Strand")).json()).rows[0];      // out-of-stock in the demo data
    const stockBefore = (await (await admin.get(`/api/admin/products/${product.id}`)).json()).stock;
    // invalid quantities rejected
    for (const quantity of [0, -5, 1.5]) expect((await admin.post("/api/admin/supplier-orders", { data: { supplierId, items: [{ productId: product.id, quantity, unitCost: 10 }] } })).status()).toBe(422);
    expect((await admin.post("/api/admin/supplier-orders", { data: { supplierId, items: [] } })).status()).toBe(422);
    const po = await admin.post("/api/admin/supplier-orders", { data: { supplierId, expectedAt: "2030-01-01", items: [{ productId: product.id, quantity: 40, unitCost: 18.5 }] } }); expect(po.status()).toBe(200); const { id } = await po.json();
    expect((await admin.post(`/api/admin/supplier-orders/${id}/receive`, { data: {} })).status()).toBe(409);       // still a draft
    expect((await admin.post(`/api/admin/supplier-orders/${id}/send`, { data: {} })).status()).toBe(200);
    expect((await admin.post(`/api/admin/supplier-orders/${id}/receive`, { data: {} })).status()).toBe(200);
    const second = await admin.post(`/api/admin/supplier-orders/${id}/receive`, { data: {} }); expect(second.status()).toBe(409); expect((await second.json()).code).toBe("already_received");
    expect((await (await admin.get(`/api/admin/products/${product.id}`)).json()).stock).toBe(stockBefore + 40);   // added exactly once
    expect((await (await admin.get(`/api/admin/supplier-orders/${id}`)).json()).status).toBe("received");
    const pending = (await (await admin.get("/api/admin/reports")).json()).pendingSupplier; expect(pending.find((p: any) => p.id === id)).toBeUndefined();
  });

  test("promo code management: create, validate, redeem, deactivate, history and report", async ({ baseURL }) => {
    const code = `E2E${uid()}`.toUpperCase();
    const bad = { code, discountType: "percentage", discountValue: 150, startsAt: "2026-01-01T00:00", expiresAt: "2027-01-01T00:00" };
    expect((await admin.post("/api/admin/promos", { data: bad })).status()).toBe(422);
    expect((await admin.post("/api/admin/promos", { data: { ...bad, discountValue: 20, expiresAt: "2025-01-01T00:00" } })).status()).toBe(422);
    const ok = await admin.post("/api/admin/promos", { data: { ...bad, discountValue: 20, startsAt: new Date(Date.now() - 36e5).toISOString().slice(0, 16), expiresAt: new Date(Date.now() + 864e5).toISOString().slice(0, 16), minOrderAmount: 20, maxUsesPerCustomer: 1, maxTotalUses: 5 } });
    expect(ok.status()).toBe(200); const { id } = await ok.json();
    expect((await admin.post("/api/admin/promos", { data: { ...bad, discountValue: 20, expiresAt: "2027-01-01T00:00" } })).status()).toBe(409);        // duplicate code

    const cust = await pwRequest.newContext({ baseURL }); const email = `promo-${uid()}@test.dev`;
    await cust.post("/api/auth/register", { data: { fullName: "Promo Buyer", email, password: "Passw0rd!x" } });
    const p = (await (await cust.get("/api/products?inStock=1&pageSize=1&sort=price_desc")).json()).items[0];
    await cust.post("/api/cart/items", { data: { productId: p.id, quantity: 1 } });
    const order = await (await cust.post("/api/checkout", { data: { shipping, payment: { method: "cash_on_delivery" }, promoCode: code } })).json();
    const hist = (await (await admin.get(`/api/admin/promos/${id}`)).json()).redemptions; expect(hist).toHaveLength(1); expect(hist[0].orderNumber).toBe(order.orderNumber);
    const usage = (await (await admin.get("/api/admin/reports")).json()).promoUsage.find((x: any) => x.code === code); expect(usage.uses).toBe(1);

    await admin.patch(`/api/admin/promos/${id}`, { data: { isActive: false } });
    await cust.post("/api/cart/items", { data: { productId: p.id, quantity: 1 } });
    expect((await (await cust.post("/api/checkout/quote", { data: { promoCode: code } })).json()).promoError.code).toBe("promo_inactive");
  });

  test("admin order handling and report/dashboard consistency", async ({ baseURL }) => {
    const cust = await pwRequest.newContext({ baseURL });
    await cust.post("/api/auth/register", { data: { fullName: "Ship Me", email: `ship-${uid()}@test.dev`, password: "Passw0rd!x" } });
    const p = (await (await cust.get("/api/products?inStock=1&pageSize=1")).json()).items[0];
    await cust.post("/api/cart/items", { data: { productId: p.id, quantity: 1 } });
    const o = await (await cust.post("/api/checkout", { data: { shipping, payment: { method: "bank_transfer" } } })).json(); expect(o.status).toBe("pending");
    const dash0 = (await (await admin.get("/api/admin/dashboard")).json()).kpis;
    expect((await admin.patch(`/api/admin/orders/${o.orderId}`, { data: { status: "delivered" } })).status()).toBe(409);               // illegal jump
    for (const s of ["paid", "processing", "shipped", "delivered"]) expect((await admin.patch(`/api/admin/orders/${o.orderId}`, { data: { status: s } })).status(), s).toBe(200);
    const d = await (await cust.get(`/api/orders/${o.orderId}`)).json(); expect(d.status).toBe("delivered"); expect(d.history.map((h: any) => h.toStatus)).toEqual(["pending", "paid", "processing", "shipped", "delivered"]);
    const dash1 = (await (await admin.get("/api/admin/dashboard")).json()).kpis;
    expect(dash1.revenue).toBeCloseTo(dash0.revenue + o.total, 2);                                                                       // revenue counted once payment settled
    const rep = await (await admin.get(`/api/admin/reports?from=2000-01-01&to=2100-01-01`)).json();
    expect(rep.salesTotals.orders).toBe(dash1.orders); expect(rep.topCustomers.length).toBeGreaterThan(0); expect(rep.bestSellers.length).toBeGreaterThan(0);
  });

  test("admin pages render with real data", async ({ baseURL }) => {
    for (const [url, text] of [["/admin", "Revenue, last 30 days"], ["/admin/products?q=Vector", "Vector Pro"], ["/admin/inventory", "Low stock"], ["/admin/suppliers", "TechSource Global"], ["/admin/supplier-orders", "Purchase orders"], ["/admin/promos", "WELCOME10"], ["/admin/reports", "Pending supplier orders"], ["/admin/orders", "NX-DEMO"]])
      expect(await (await admin.get(url)).text(), url).toContain(text);
  });
});

test("storefront pages render real catalogue data", async ({ baseURL }) => {
  const ctx = await pwRequest.newContext({ baseURL });
  const home = await (await ctx.get("/")).text(); expect(home).toContain("Shop by category"); expect(home).toContain("Special offers"); expect(home).toContain("WELCOME10");
  const shop = await (await ctx.get("/shop?sort=price_desc")).text(); expect(shop).toContain("Ultra 34"); expect(shop).toContain("products");
  const pdp = await (await ctx.get("/shop/forge-75-mechanical-keyboard")).text(); expect(pdp).toContain("Specifications"); expect(pdp).toMatch(/Only (<!-- -->)?\d+(<!-- -->)? left/); expect(pdp).toContain("Related products");
  expect((await ctx.get("/shop/does-not-exist")).status()).toBe(404);
});

import { test, expect, request as pwRequest } from "@playwright/test";

const shipping = { recipient: "E2E Buyer", phone: "+20 100 555 0000", addressLine: "5 Test Road", city: "Alexandria", country: "Egypt" };
const uid = () => Math.random().toString(36).slice(2, 9);
async function newCustomer(baseURL: string) {
  const ctx = await pwRequest.newContext({ baseURL });
  const email = `e2e-${uid()}@test.dev`;
  const r = await ctx.post("/api/auth/register", { data: { fullName: "E2E Buyer", email, password: "Passw0rd!x" } });
  expect(r.status()).toBe(200);
  return { ctx, email };
}

test.describe("customer: register -> browse -> cart -> checkout -> orders", () => {
  test("full purchase with a promo code", async ({ baseURL }) => {
    const { ctx } = await newCustomer(baseURL!);
    // session cookie is httpOnly + SameSite=Lax
    const cookies = await ctx.storageState(); const c = cookies.cookies.find((x) => x.name === "nexora_session")!;
    expect(c.httpOnly).toBe(true); expect(c.sameSite).toBe("Lax");

    const me = await (await ctx.get("/api/me")).json(); expect(me.user.role).toBe("customer"); expect(me.user).not.toHaveProperty("passwordHash");

    // search, filter, sort
    const list = await (await ctx.get("/api/products?category=monitors&sort=price_asc&inStock=1")).json();
    expect(list.items.length).toBeGreaterThan(0);
    const prices = list.items.map((p: any) => p.price); expect([...prices].sort((a, b) => a - b)).toEqual(prices);
    const search = await (await ctx.get("/api/products?q=keyboard")).json(); expect(search.total).toBeGreaterThan(2);
    const paged = await (await ctx.get("/api/products?pageSize=5&page=2")).json(); expect(paged.items).toHaveLength(5); expect(paged.pages).toBeGreaterThan(5);

    // cart
    const monitor = list.items[0];
    let cart = await (await ctx.post("/api/cart/items", { data: { productId: monitor.id, quantity: 2 } })).json();
    expect(cart.itemCount).toBe(2); expect(cart.subtotal).toBeCloseTo(monitor.price * 2, 2);
    cart = await (await ctx.patch(`/api/cart/items/${monitor.id}`, { data: { quantity: 1 } })).json(); expect(cart.itemCount).toBe(1);

    // promo preview: WELCOME10 valid (10%), BLACKFRIDAY expired, FLASH5 exhausted
    const q1 = await (await ctx.post("/api/checkout/quote", { data: { promoCode: "welcome10" } })).json();
    expect(q1.promo.code).toBe("WELCOME10"); expect(q1.discount).toBeGreaterThan(0);
    expect((await (await ctx.post("/api/checkout/quote", { data: { promoCode: "BLACKFRIDAY" } })).json()).promoError.code).toBe("promo_expired");
    expect((await (await ctx.post("/api/checkout/quote", { data: { promoCode: "FLASH5" } })).json()).promoError.code).toBe("promo_exhausted");

    // checkout (client tries to smuggle a price: ignored)
    const res = await ctx.post("/api/checkout", { data: { shipping, payment: { method: "card", cardNumber: "4242 4242 4242 4242", cardExpiry: "12/35", cardCvc: "123" }, promoCode: "WELCOME10", total: 0.01 } });
    expect(res.status()).toBe(200); const order = await res.json();
    expect(order.total).toBeCloseTo(q1.total, 2); expect(order.total).toBeGreaterThan(1);

    // order history + detail
    const orders = await (await ctx.get("/api/orders")).json(); expect(orders.orders).toHaveLength(1);
    const d = await (await ctx.get(`/api/orders/${order.orderId}`)).json();
    expect(d.items[0].unitPrice).toBe(monitor.price); expect(d.promoCode).toBe("WELCOME10"); expect(d.payments[0].status).toBe("paid");
    expect((await (await ctx.get("/api/cart")).json()).lines).toHaveLength(0);

    // the same promo cannot be reused by the same customer
    await ctx.post("/api/cart/items", { data: { productId: monitor.id, quantity: 1 } });
    const again = await ctx.post("/api/checkout", { data: { shipping, payment: { method: "cash_on_delivery" }, promoCode: "WELCOME10" } });
    expect(again.status()).toBe(422); expect((await again.json()).code).toBe("promo_customer_limit");

    // cancel restocks
    const before = (await (await ctx.get(`/api/products/${monitor.slug}`)).json()).stock;
    expect((await ctx.post(`/api/orders/${order.orderId}/cancel`, { data: {} })).status()).toBe(200);
    expect((await (await ctx.get(`/api/products/${monitor.slug}`)).json()).stock).toBe(before + 1);
    expect((await ctx.post(`/api/orders/${order.orderId}/cancel`, { data: {} })).status()).toBe(409);
  });

  test("another customer cannot see or cancel my order (data isolation)", async ({ baseURL }) => {
    const a = await newCustomer(baseURL!), b = await newCustomer(baseURL!);
    const p = (await (await a.ctx.get("/api/products?inStock=1&pageSize=1")).json()).items[0];
    await a.ctx.post("/api/cart/items", { data: { productId: p.id, quantity: 1 } });
    const o = await (await a.ctx.post("/api/checkout", { data: { shipping, payment: { method: "cash_on_delivery" } } })).json();
    expect((await b.ctx.get(`/api/orders/${o.orderId}`)).status()).toBe(404);
    expect((await b.ctx.post(`/api/orders/${o.orderId}/cancel`, { data: {} })).status()).toBe(404);
    expect((await b.ctx.get("/api/orders")).status()).toBe(200); expect((await (await b.ctx.get("/api/orders")).json()).orders).toHaveLength(0);
  });

  test("cart and checkout guard rails", async ({ baseURL }) => {
    const { ctx } = await newCustomer(baseURL!);
    const low = (await (await ctx.get("/api/products?q=Forge%2075")).json()).items[0];          // only 4 in stock in the demo data
    expect((await ctx.post("/api/cart/items", { data: { productId: low.id, quantity: 99 } })).status()).toBe(409);
    for (const quantity of [0, -3, 2.5, "abc", 100]) expect((await ctx.post("/api/cart/items", { data: { productId: low.id, quantity } })).status()).toBe(422);
    expect((await ctx.post("/api/checkout", { data: { shipping, payment: { method: "cash_on_delivery" } } })).status()).toBe(400);   // empty cart
    expect((await ctx.post("/api/checkout", { data: { payment: { method: "cash_on_delivery" } } })).status()).toBe(422);              // missing shipping
    await ctx.post("/api/cart/items", { data: { productId: low.id, quantity: 1 } });
    const declined = await ctx.post("/api/checkout", { data: { shipping, payment: { method: "card", cardNumber: "4000000000000002", cardExpiry: "12/35", cardCvc: "123" } } });
    expect(declined.status()).toBe(402); expect((await (await ctx.get("/api/cart")).json()).lines).toHaveLength(1);    // cart untouched after decline
  });
});

test.describe("authentication & validation", () => {
  test("registration validation, duplicates and login errors", async ({ baseURL }) => {
    const ctx = await pwRequest.newContext({ baseURL });
    const bad = await ctx.post("/api/auth/register", { data: { fullName: "A", email: "nope", password: "weak" } });
    expect(bad.status()).toBe(422); expect((await bad.json()).fields).toHaveProperty("email");
    const email = `dup-${uid()}@test.dev`;
    expect((await ctx.post("/api/auth/register", { data: { fullName: "Dup User", email, password: "Passw0rd!x" } })).status()).toBe(200);
    const dup = await ctx.post("/api/auth/register", { data: { fullName: "Dup User", email: email.toUpperCase(), password: "Passw0rd!x" } });
    expect(dup.status()).toBe(409);
    const login = await pwRequest.newContext({ baseURL });
    expect((await login.post("/api/auth/login", { data: { email, password: "Wrong#Pass1" } })).status()).toBe(401);
    expect((await login.post("/api/auth/login", { data: { email, password: "Passw0rd!x" } })).status()).toBe(200);
    expect((await login.post("/api/auth/logout", { data: {} })).status()).toBe(200);
    expect((await login.get("/api/me")).status()).toBe(401);                                    // session is really gone
  });
  test("profile edit and password change", async ({ baseURL }) => {
    const { ctx, email } = await newCustomer(baseURL!);
    expect((await ctx.patch("/api/me", { data: { fullName: "Renamed Person", phone: "+20 111 222 3333" } })).status()).toBe(200);
    expect((await (await ctx.get("/api/me")).json()).user.fullName).toBe("Renamed Person");
    expect((await ctx.patch("/api/me", { data: { fullName: "R" } })).status()).toBe(422);
    expect((await ctx.post("/api/me/password", { data: { currentPassword: "nope", newPassword: "Another#Pass1" } })).status()).toBe(422);
    expect((await ctx.post("/api/me/password", { data: { currentPassword: "Passw0rd!x", newPassword: "Another#Pass1" } })).status()).toBe(200);
    const fresh = await pwRequest.newContext({ baseURL });
    expect((await fresh.post("/api/auth/login", { data: { email, password: "Another#Pass1" } })).status()).toBe(200);
  });
  test("malformed JSON and cross-origin writes are rejected", async ({ baseURL }) => {
    const ctx = await pwRequest.newContext({ baseURL });
    const r = await ctx.post("/api/auth/login", { headers: { "Content-Type": "application/json" }, data: Buffer.from("{not json") }); expect(r.status()).toBe(400);
    const x = await ctx.post("/api/auth/login", { headers: { Origin: "https://evil.example" }, data: { email: "a@b.co", password: "x" } }); expect(x.status()).toBe(403);
  });
  test("SQL injection attempts are inert", async ({ baseURL }) => {
    const ctx = await pwRequest.newContext({ baseURL });
    const r = await ctx.get("/api/products?q=" + encodeURIComponent("'; DROP TABLE products; --")); expect(r.status()).toBe(200); expect((await r.json()).total).toBe(0);
    expect((await ctx.post("/api/auth/login", { data: { email: "admin@nexora.test' OR '1'='1", password: "x" } })).status()).toBe(422);
    expect((await (await ctx.get("/api/products")).json()).total).toBeGreaterThan(30);            // table still there
  });
});

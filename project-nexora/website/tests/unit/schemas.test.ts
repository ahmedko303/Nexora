import { describe, it, expect } from "vitest";
import { registerSchema, loginSchema, cartAddSchema, checkoutSchema, promoSchema, supplierOrderSchema, adjustmentSchema, productSchema } from "@/lib/schemas";

const err = (r: any) => (r.success ? null : r.error.issues.map((i: any) => i.message).join("|"));

describe("registration validation", () => {
  const ok = { fullName: "Omar Hassan", email: "Omar@Example.com", password: "Strong#Pass1" };
  it("accepts valid input and lower-cases the email", () => { const r = registerSchema.safeParse(ok); expect(r.success && r.data.email).toBe("omar@example.com"); });
  it("rejects a bad email", () => expect(err(registerSchema.safeParse({ ...ok, email: "nope" }))).toMatch(/valid email/));
  it.each([["short1A", /at least 8/], ["alllowercase1", /uppercase/], ["ALLUPPERCASE1", /lowercase/], ["NoNumbersHere", /number/]])("rejects password %s", (pw, re) => expect(err(registerSchema.safeParse({ ...ok, password: pw }))).toMatch(re));
  it("rejects a one-character name", () => expect(err(registerSchema.safeParse({ ...ok, fullName: "O" }))).toMatch(/at least 2/));
  it("login requires a password", () => expect(err(loginSchema.safeParse({ email: "a@b.co", password: "" }))).toMatch(/required/));
});

describe("cart quantities", () => {
  it.each([0, -1, 100, 1.5, "abc"])("rejects %s", (q) => expect(cartAddSchema.safeParse({ productId: 1, quantity: q }).success).toBe(false));
  it("accepts 1..99", () => { expect(cartAddSchema.safeParse({ productId: 1, quantity: 1 }).success).toBe(true); expect(cartAddSchema.safeParse({ productId: 1, quantity: "99" }).success).toBe(true); });
});

describe("checkout payload", () => {
  const shipping = { recipient: "A Person", phone: "+20 100 555 0000", addressLine: "1 Test Street", city: "Cairo", country: "Egypt" };
  it("accepts COD and normalises the promo code", () => { const r = checkoutSchema.safeParse({ shipping, payment: { method: "cash_on_delivery" }, promoCode: " welcome10 " }); expect(r.success && r.data.promoCode).toBe("WELCOME10"); });
  it("requires card details for card payments", () => expect(checkoutSchema.safeParse({ shipping, payment: { method: "card" } }).success).toBe(false));
  it("strips client-supplied prices/totals (never trusted)", () => { const r: any = checkoutSchema.safeParse({ shipping, payment: { method: "cash_on_delivery" }, total: 0.01, items: [{ price: 1 }] }); expect(r.success).toBe(true); expect(r.data.total).toBeUndefined(); expect(r.data.items).toBeUndefined(); });
  it("rejects an invalid phone", () => expect(checkoutSchema.safeParse({ shipping: { ...shipping, phone: "abc" }, payment: { method: "cash_on_delivery" } }).success).toBe(false));
});

describe("admin validation", () => {
  const base = { code: "save10", discountType: "percentage", discountValue: 10, startsAt: "2026-01-01T00:00", expiresAt: "2026-02-01T00:00" };
  it("promo accepts a valid percentage", () => expect(promoSchema.safeParse(base).success).toBe(true));
  it("promo rejects >100%", () => expect(err(promoSchema.safeParse({ ...base, discountValue: 150 }))).toMatch(/exceed 100/));
  it("promo rejects expiry before start", () => expect(err(promoSchema.safeParse({ ...base, expiresAt: "2025-12-01T00:00" }))).toMatch(/after the start/));
  it("promo rejects zero/negative discounts", () => { expect(promoSchema.safeParse({ ...base, discountValue: 0 }).success).toBe(false); expect(promoSchema.safeParse({ ...base, discountValue: -5 }).success).toBe(false); });
  it("supplier order needs items with positive whole quantities", () => {
    const so = { supplierId: 1, items: [{ productId: 1, quantity: 5, unitCost: 10 }] };
    expect(supplierOrderSchema.safeParse(so).success).toBe(true);
    expect(supplierOrderSchema.safeParse({ ...so, items: [] }).success).toBe(false);
    expect(supplierOrderSchema.safeParse({ ...so, items: [{ productId: 1, quantity: 0, unitCost: 10 }] }).success).toBe(false);
    expect(supplierOrderSchema.safeParse({ ...so, items: [{ productId: 1, quantity: -3, unitCost: 10 }] }).success).toBe(false);
    expect(supplierOrderSchema.safeParse({ ...so, items: [{ productId: 1, quantity: 2.5, unitCost: 10 }] }).success).toBe(false);
  });
  it("adjustment cannot be zero and needs a reason", () => { expect(adjustmentSchema.safeParse({ productId: 1, quantityChange: 0, note: "recount" }).success).toBe(false); expect(adjustmentSchema.safeParse({ productId: 1, quantityChange: 3, note: "" }).success).toBe(false); });
  it("product rejects negative price", () => expect(productSchema.safeParse({ sku: "NX-1", name: "Thing", categoryId: 1, price: -1 }).success).toBe(false));
});

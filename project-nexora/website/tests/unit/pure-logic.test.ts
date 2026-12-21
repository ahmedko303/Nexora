import { describe, it, expect } from "vitest";
import { computeDiscountCents } from "@/server/promo";
import { shippingCents, simulateCardPayment } from "@/server/checkout";
import { slugify, money, toCents } from "@/lib/utils";

describe("promo discount maths (integer cents)", () => {
  const pct = (v: number, max: number | null = null) => ({ discount_type: "percentage" as const, discount_value: v, max_discount_amount: max });
  const fix = (v: number) => ({ discount_type: "fixed" as const, discount_value: v, max_discount_amount: null });
  it("percentage rounds to the cent", () => { expect(computeDiscountCents(pct(10), 12999)).toBe(1300); expect(computeDiscountCents(pct(15), 3333)).toBe(500); });
  it("percentage respects the cap", () => expect(computeDiscountCents(pct(20, 100), 100000)).toBe(10000));
  it("fixed discount never exceeds the subtotal", () => expect(computeDiscountCents(fix(50), 3000)).toBe(3000));
  it("100% gives the full subtotal, never more", () => expect(computeDiscountCents(pct(100), 4567)).toBe(4567));
  it("zero subtotal gives zero", () => expect(computeDiscountCents(pct(10), 0)).toBe(0));
});

describe("shipping rule", () => {
  it("is $9.99 under $150", () => expect(shippingCents(14999)).toBe(999));
  it("is free from $150", () => expect(shippingCents(15000)).toBe(0));
  it("is zero for an empty basket", () => expect(shippingCents(0)).toBe(0));
});

describe("simulated card gateway", () => {
  const ok = { cardNumber: "4242424242424242", cardExpiry: "12/35", cardCvc: "123" };
  it("approves a valid card and returns the last 4 digits", () => { const r = simulateCardPayment(ok); expect(r.last4).toBe("4242"); expect(r.ref).toMatch(/^SIM-/); });
  it("rejects numbers that fail the Luhn check", () => expect(() => simulateCardPayment({ ...ok, cardNumber: "4242424242424241" })).toThrow(/not valid/));
  it("rejects expired cards", () => expect(() => simulateCardPayment({ ...ok, cardExpiry: "01/20" })).toThrow(/expired/));
  it("declines the 0002 test card", () => expect(() => simulateCardPayment({ ...ok, cardNumber: "4000000000000002" })).toThrow(/declined/));
});

describe("helpers", () => {
  it("slugify", () => expect(slugify("Forge 75 — Mechanical Keyboard!")).toBe("forge-75-mechanical-keyboard"));
  it("money formatting and cents", () => { expect(money(1234.5)).toBe("$1,234.50"); expect(toCents("19.99")).toBe(1999); });
});

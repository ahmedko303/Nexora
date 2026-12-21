import { describe, it, expect } from "vitest";
import { createUser, sql } from "../helpers";
import { hashPassword, verifyPassword, authenticate } from "@/server/auth";

describe("authentication primitives", () => {
  it("never stores plaintext: bcrypt hash that verifies", async () => {
    const h = await hashPassword("Secret#123"); expect(h).not.toContain("Secret"); expect(h).toMatch(/^\$2[aby]\$/);
    expect(await verifyPassword("Secret#123", h)).toBe(true); expect(await verifyPassword("secret#123", h)).toBe(false);
  });
  it("two hashes of the same password differ (salted)", async () => expect(await hashPassword("Same#pass1")).not.toBe(await hashPassword("Same#pass1")));
  it("authenticates with the right password, case-insensitive email", async () => {
    const u = await createUser("customer", { password: "Right#Pass1" });
    expect((await authenticate(u.email.toUpperCase(), "Right#Pass1"))?.id).toBe(u.id);
    expect(await authenticate(u.email, "Wrong#Pass1")).toBeNull(); expect(await authenticate("nobody@test.dev", "Right#Pass1")).toBeNull();
  });
  it("disabled accounts cannot sign in", async () => { const u = await createUser("customer", { password: "Right#Pass1", active: false }); expect(await authenticate(u.email, "Right#Pass1")).toBeNull(); });
  it("roles are limited to customer/admin", async () => { await expect(sql("INSERT INTO users (email, password_hash, full_name, role) VALUES ('r@x.co','h','Role Test','superuser')")).rejects.toThrow(/invalid input value for enum/); });
  it("session tokens are stored hashed", async () => {
    const [c] = await sql("SELECT character_maximum_length l FROM information_schema.columns WHERE table_name='sessions' AND column_name='token_hash'") as any[]; expect(c.l).toBe(64);
  });
});

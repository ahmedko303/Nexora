// Real-browser workflows. Requires:  npx playwright install chromium   then   npx playwright test --project=ui
import { test, expect } from "@playwright/test";

const uid = () => Math.random().toString(36).slice(2, 8);

test("customer registers, adds to cart, checks out with a promo code and sees the order", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Browser Buyer");
  await page.getByLabel("Email").fill(`browser-${uid()}@test.dev`);
  await page.getByLabel("Password").fill("Passw0rd!x");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL("/");

  await page.goto("/shop?q=mousepad");
  await page.getByRole("link", { name: /Nova Control Mousepad/ }).click();
  await page.getByRole("button", { name: "Add to cart" }).click();
  await expect(page.getByText("Added to your cart.")).toBeVisible();
  await page.goto("/cart"); await page.getByRole("link", { name: "Proceed to checkout" }).click();

  await page.getByRole("button", { name: "Continue to shipping" }).click();
  await page.getByRole("button", { name: "Continue to payment" }).click();                  // required fields are validated
  await expect(page.getByText("Address must be at least 5 characters")).toBeVisible();
  await page.getByLabel("Address").fill("12 Browser Street"); await page.getByLabel("City").fill("Alexandria"); await page.getByLabel("Country").fill("Egypt");
  await page.getByLabel("Phone").fill("+20 100 555 0000");
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await page.getByLabel("Promo code").fill("WELCOME10"); await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByText(/WELCOME10 applied/)).toBeVisible();
  await page.getByLabel("Card number").fill("4242 4242 4242 4242"); await page.getByLabel(/Expiry/).fill("12/35"); await page.getByLabel("Security code").fill("123");
  await page.getByRole("button", { name: "Review order" }).click();
  await page.getByRole("button", { name: /Place order/ }).click();
  await expect(page.getByText(/has been placed/)).toBeVisible();
  await page.goto("/account/orders"); await expect(page.getByRole("link", { name: /^NX-/ }).first()).toBeVisible();
});

test("admin receives a supplier delivery once", async ({ page }) => {
  await page.goto("/login"); await page.getByLabel("Email").fill("admin@nexora.test"); await page.getByLabel("Password").fill("Admin#12345");
  await page.getByRole("button", { name: "Sign in" }).click(); await expect(page).toHaveURL(/\/admin/);
  await page.goto("/admin/supplier-orders?status=ordered"); await page.getByRole("link", { name: /PO #/ }).first().click();
  await page.getByRole("button", { name: "Confirm delivery received" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirm received" }).click();
  await expect(page.getByText("Delivery received: stock updated.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm delivery received" })).toHaveCount(0);
});

test("layout holds up on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 }); await page.goto("/shop");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: "Open menu" }).click(); await expect(page.getByRole("link", { name: "All products" })).toBeVisible();
});

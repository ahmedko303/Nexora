# Tests

The test code lives next to the application so that it can share its dependencies: **`website/tests/`**

* `website/tests/unit/` — pure logic and validation schemas (Vitest)
* `website/tests/integration/` — database constraints, transactions, checkout, promo codes, supplier receiving, inventory, authentication, against a real PostgreSQL test database (Vitest)
* `website/tests/e2e/api/` — end-to-end workflows over HTTP (Playwright request client, runs without a browser)
* `website/tests/e2e/ui/` — browser workflows (Playwright + Chromium)

Run instructions and results: [`../docs/testing.md`](../docs/testing.md).

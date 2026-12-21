# NEXORA — Testing

All numbers below come from actual runs (PostgreSQL 16, Node 22, Next.js 15.5 production build).

## How to run
```bash
cd website
npm test                          # Vitest: unit + integration against the TEST database (rebuilt from database_DDL.sql each run)
npm run build
npx playwright test --project=api # HTTP-level end-to-end workflows against `next start` + a freshly seeded TEST database
npx playwright install chromium && npx playwright test --project=ui   # real-browser workflows
```
`TEST_DATABASE_URL` must point at a database whose name contains `test`; both suites refuse to reset anything else, so the development database is never touched.

## Results of the last full run
| Suite | Files | Tests | Result |
|---|---|---|---|
| Unit (`tests/unit`) | 2 | 39 | **39 passed** |
| Integration, real PostgreSQL (`tests/integration`) | 4 | 80 | **80 passed** |
| End-to-end over HTTP (`tests/e2e/api`, Playwright request client) | 2 | 18 | **18 passed** |
| End-to-end in a browser (`tests/e2e/ui`) | 1 | 3 | **written, NOT executed** — see below |

Total executed: **137 passed, 0 failed.**

### What was not run, and why
The `ui` project needs a Playwright-managed Chromium. The build environment could not download one (the download host is not reachable from the sandbox), so the three browser specs (customer purchase with promo code, admin receiving a delivery, mobile layout) have **not been executed**. They are included so they can be run with the command above; treat them as untested. The same workflows are covered at the HTTP level by the 18 executed API tests, and the pages were rendered in a real WebKit engine to produce the screenshots in the report.

## Coverage map
| Area | Where | Highlights |
|---|---|---|
| Authentication | `auth.test.ts`, `customer-journey.spec.ts` | hash is bcrypt and salted; case-insensitive login; disabled accounts blocked; session cookie is httpOnly/SameSite=Lax; logout really ends the session; profile edit; password change |
| Authorization | `admin-workflows.spec.ts` | anonymous → 401 and customer → 403 on every admin API (reads and writes); non-admins redirected from `/admin`; admins cannot shop; no password hashes in responses; cross-origin writes blocked; other customers' orders → 404 |
| Product operations | `admin-workflows.spec.ts`, `supplier-inventory.test.ts` | create/edit with validation, duplicate SKU, archive/restore, hard-delete refused when history exists |
| Cart | `checkout.test.ts` | merge lines, limits vs stock, archived/out-of-stock products, per-customer isolation, stock dropping below cart quantity |
| Promo codes | `checkout.test.ts`, `schemas.test.ts`, `db-constraints.test.ts` | percentage/fixed/cap, expired, not started, inactive, unknown, minimum order, per-customer and total limits, **concurrent** redemptions, failed checkout consumes nothing, DB trigger blocks over-limit even when the app is bypassed |
| Checkout | `checkout.test.ts` | happy path, shipping rule, COD/bank/card flows, price snapshot, empty cart, ignored client prices, stock vanishing, **2 buyers/1 item**, **20 buyers/5 items**, double submit, declined card, forced failure mid-transaction → full rollback |
| Inventory | `supplier-inventory.test.ts`, `db-constraints.test.ts` | ledger-only changes, no negative stock, immutable ledger, adjustments with reasons, low/out-of-stock flags, valuation, ledger equals stock |
| Supplier receiving | `supplier-inventory.test.ts`, API spec | stock added once, unit cost updated, second and **simultaneous** receive rejected, drafts/cancelled cannot be received, invalid/duplicate quantities rejected, items frozen after sending |
| Order history | `checkout.test.ts`, API spec | list, detail, status history, cancel restocks and refunds once, full lifecycle |
| Database constraints | `db-constraints.test.ts` | 28 tests: negative values, duplicates, enums, formats, cart quantity bounds, state machines, immutability, FK RESTRICT, delete bans |
| Reports | `supplier-inventory.test.ts`, API spec | dashboard KPIs equal direct SQL aggregates; revenue reacts to settled payments; report totals agree with the dashboard |
| Security | API spec | SQL-injection strings are inert; malformed JSON → 400; validation errors → 422 with field messages |

## Defects the tests found (and that were fixed)
1. **Double-submitted checkout created two orders and deducted stock twice.** The second transaction waited for the cart lock but then reused its stale view of the cart lines. Fixed by locking the cart row in a separate statement before reading the lines. Regression test: "double-submitting the same checkout creates one order".
2. Header navigation wrapped onto two lines at 1280 px (found while reviewing screenshots) — fixed.
3. During development, `buttonClass()` lived in a client module and was called from server components, which returned 500 on the home page — moved to a server-safe module (found by the smoke test of every page).

## Manual smoke checks performed
Every storefront and admin page returns the expected status as anonymous, customer and admin (e.g. `/admin` → 307 for anonymous and customers, 200 for admins; another customer's order → 404).

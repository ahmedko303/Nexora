# NEXORA — Database design

PostgreSQL 16. The canonical definition is [`../database_DDL.sql`](../database_DDL.sql); the diagram ([`erd.mmd`](erd.mmd), rendered in [`erd.png`](erd.png)) and the column-level reference ([`schema-reference.md`](schema-reference.md)) are **generated from the live database** by `tools/gen_erd.py`, so they cannot drift from the implementation.

**Size:** 20 tables · 28 foreign keys · 50 CHECK constraints · 23 triggers · 55 indexes · 3 views · 7 enum types.

## 1. Entities and why they exist

| Entity | Purpose | Primary key | Notes |
|---|---|---|---|
| `users` | Every account. `role` enum (`customer`/`admin`) | `id` (identity) | A separate `roles` table would hold two static rows and no attributes, so the role is an enum. Email is unique case-insensitively (`lower(email)` unique index). |
| `sessions` | Server-side login sessions | `id` | Only the SHA-256 of the cookie token is stored. |
| `categories`, `products`, `product_images` | Catalogue | `id` | Products are archived (`is_active`), never deleted once they have history. |
| `inventory` | Current stock per product (1:1 with `products`) | `product_id` (also FK) | Separated from `products` because it changes on every sale; this keeps catalogue rows cold and locks narrow. |
| `inventory_movements` | Append-only stock ledger | `id` | Source of truth for stock; `inventory.quantity_on_hand` is maintained from it by a trigger. |
| `suppliers`, `product_suppliers` | Who sells what, at what cost | `id` / `(product_id, supplier_id)` | `product_suppliers` resolves the M:N relationship; `unit_cost` depends on the *pair*. |
| `supplier_orders`, `supplier_order_items` | Purchase orders | `id` | Order totals are **not stored**; the view `v_supplier_order_totals` derives them. |
| `carts`, `cart_items` | One open cart per customer | `id` / `(cart_id, product_id)` | |
| `orders`, `order_items` | Customer orders and their lines | `id` | `order_number` is a unique business key. |
| `payments` | Payment attempts per order (1:N) | `id` | Simulated gateway; only `card_last4` is kept. |
| `promo_codes`, `promo_redemptions` | Discount codes and each use | `id` | One redemption per order (`order_id` unique). |
| `order_status_history` | Audit trail of status changes | `id` | Written by trigger. |
| `newsletter_subscribers` | Marketing opt-ins from the home page | `id` | Needed to make the newsletter section functional. |

Shipping information is stored **on the order** (`ship_*` columns). It is a historical fact about one order (where *this* parcel went), so it depends only on `order_id`; a separate address table would have no other use in the required features.

## 2. Relationships and cardinalities

| Relationship | Cardinality | Implemented by |
|---|---|---|
| User → Session | 1 : N | `sessions.user_id` (CASCADE) |
| User → Cart | 1 : 0..1 | `carts.user_id` UNIQUE |
| Cart ↔ Product | M : N | `cart_items` (PK `(cart_id, product_id)`) |
| User → Order | 1 : N | `orders.user_id` (RESTRICT) |
| Order ↔ Product | M : N | `order_items`, UNIQUE `(order_id, product_id)` |
| Order → Payment | 1 : N | `payments.order_id` |
| Order → PromoRedemption | 1 : 0..1 | `promo_redemptions.order_id` UNIQUE |
| PromoCode → PromoRedemption | 1 : N | `promo_redemptions.promo_code_id` |
| PromoCode → Order | 1 : N (optional) | `orders.promo_code_id` (nullable) |
| Category → Product | 1 : N | `products.category_id` (RESTRICT) |
| Product → Inventory | 1 : 1 | `inventory.product_id` PK+FK |
| Product → InventoryMovement | 1 : N | `inventory_movements.product_id` |
| Product ↔ Supplier | M : N | `product_suppliers` |
| Supplier → SupplierOrder → items → Product | 1 : N, M : N | `supplier_orders`, `supplier_order_items` |

Referential actions: history-bearing parents use **RESTRICT** (users, products, orders, promo codes, suppliers); pure children use **CASCADE** (cart items, sessions, product images); audit columns that point at users use **SET NULL**.

## 3. Normalization

### 1NF
Every column holds a single atomic value; every table has a primary key; there are no repeating groups. The one multi-valued thing in the domain — the lines of an order, cart or purchase order — lives in child tables (`order_items`, `cart_items`, `supplier_order_items`) rather than in columns such as `item1, item2`. `products.specs` is a JSONB bag of descriptive key/values used only for display and never queried relationally; no business rule depends on its contents.

### 2NF (no partial dependencies)
Only tables with composite keys can violate 2NF:

* `cart_items (cart_id, product_id) → quantity, added_at` — both attributes describe the pair.
* `product_suppliers (product_id, supplier_id) → unit_cost, is_preferred` — the cost depends on the supplier **and** the product, not on either alone.
* `order_items` and `supplier_order_items` use a surrogate `id` with a UNIQUE `(order, product)` pair; the non-key columns (`quantity`, `unit_price`/`unit_cost`) depend on that pair.

### 3NF (no transitive dependencies)
Functional dependencies (non-trivial, `→` determines):

* `users`: `id → email, password_hash, full_name, phone, role, is_active`; `email → id` (candidate key).
* `products`: `id → sku, slug, name, description, category_id, price, unit_cost, …`; `sku → id`; `slug → id`. Category attributes (`name`, `slug`) are in `categories`, not repeated in `products` (`category_id → category.*`).
* `orders`: `id → order_number, user_id, status, …`; `order_number → id`. Customer name/email are **not** copied onto the order (`user_id → users.*`).
* `supplier_orders`: `id → supplier_id, status, …`. Supplier details live only in `suppliers`; the **total cost is not stored** because `total = Σ quantity × unit_cost` is derivable (storing it would create a dependency on non-key data).
* `inventory`: `product_id → quantity_on_hand, reorder_threshold, reorder_quantity`.
* `promo_codes`: `id → …`, `code → id`.

In every table each non-key attribute depends on "the key, the whole key, and nothing but the key".

### Deliberate denormalization (and why)
These are *snapshots of historical facts*, not redundancy:

| Where | What | Why it is required |
|---|---|---|
| `order_items.product_name`, `product_sku`, `unit_price` | Copied from `products` at purchase time | The price the customer paid must not change when the catalogue price changes. Without the copy, history would be rewritten. |
| `orders.subtotal`, `discount_amount`, `shipping_fee`, `total` | Stored totals | Same reason: the discount rules, shipping threshold and prices can change later. A CHECK (`total = subtotal − discount + shipping`) and a trigger (amounts are immutable after placement) guard consistency; tests verify `subtotal = Σ order_items`. |
| `orders.ship_*` | Address typed at checkout | A fact about this order; the customer may later move. |
| `inventory.quantity_on_hand` | Equals `Σ inventory_movements.quantity_change` | Reading stock must be O(1) and lockable per product. The ledger is the source of truth; a trigger maintains the figure and a test asserts equality. |
| `products.unit_cost` | Last known cost | Drives inventory valuation; refreshed when a purchase order is received. |

## 4. Integrity enforced in the database

* **Keys:** 20 primary keys, 28 foreign keys, UNIQUE on email (case-insensitive), SKU, slug, promo `code`, `order_number`, `transaction_ref`, `token_hash`, supplier/category names.
* **CHECK** (50): non-negative prices/costs/stock/thresholds; positive quantities (`1..99` in carts and order lines, `> 0` for supplier items and ledger movements ≠ 0); percentage ≤ 100; `expires_at > starts_at`; `discount_amount ≤ subtotal`; `total = subtotal − discount + shipping`; movement sign must match type (a sale cannot add stock); adjustments need a reason; received ⇔ `received_at` set; paid/refunded ⇔ `paid_at` set; email/phone/slug formats.
* **Partial unique indexes:** one primary image per product, one preferred supplier per product.
* **Triggers** (23) — each exists to protect something the application alone cannot guarantee:

| Trigger | Fires on | Why |
|---|---|---|
| `trg_movement_apply` | INSERT `inventory_movements` | Applies the change to `inventory` in the same statement. The row lock serialises concurrent sales of one product and the `quantity_on_hand >= 0` CHECK rejects overselling even if application code is wrong. Also stamps `quantity_after`. |
| `trg_inventory_guard` | UPDATE `inventory` | Stock can only change through the ledger. |
| `trg_movements_immutable` | UPDATE/DELETE movements | The ledger is an audit log. |
| `trg_product_inventory` | INSERT `products` | Every product gets its inventory row. |
| `trg_orders_status_guard` | UPDATE `orders` | State machine `pending→paid/processing/cancelled → … → delivered`; writes `order_status_history`; freezes amounts, owner and promo. |
| `trg_orders_initial_status` | INSERT `orders` | First history row. |
| `trg_payments_status_guard` | UPDATE `payments` | `pending→paid/failed`, `paid→refunded` only. |
| `trg_redemption_enforce` | INSERT `promo_redemptions` | Locks the promo row, re-checks active/window/minimum/total limit/per-customer limit. Last line of defence against concurrent redemptions. |
| `trg_supplier_order_guard` | UPDATE `supplier_orders` | `draft→ordered→received`, cancel from draft/ordered; terminal states are final, so **a delivery cannot be received twice**. |
| `trg_supplier_items_guard` | I/U/D items | Items are frozen once the order leaves `draft`. |
| `trg_orders_no_delete`, `trg_order_items_no_delete`, `trg_payments_no_delete`, `trg_redemptions_no_delete`, `trg_order_items_no_update` | DELETE/UPDATE | Transaction history is never destroyed or rewritten. |
| `trg_carts_customer_only`, `trg_orders_customer_only` | INSERT | Admin accounts cannot own carts or orders. |
| `trg_*_updated` (6) | UPDATE | Maintain `updated_at`. |

* **Views** (derived data, never stored): `v_order_item_totals`, `v_supplier_order_totals`, `v_inventory_status` (low/out-of-stock flags and valuation).

## 5. Transactions and concurrency

All multi-step operations run in a single transaction (`withTx`, `READ COMMITTED` with explicit row locks; deadlock/serialization failures are retried up to 3 times):

| Operation | What is locked | Result on failure |
|---|---|---|
| **Checkout** | cart row (`FOR UPDATE`, own statement) → inventory rows of the products, ordered by id (no deadlocks) → promo row | Whole transaction rolls back: no order, no stock change, no redemption, cart intact. |
| **Receive supplier order** | the supplier order row (`FOR UPDATE`) | A second receive sees `received` and is refused; stock is added exactly once. |
| **Inventory adjustment** | the inventory row | Cannot go below zero. |
| **Cancel order** | the order row | Restocks via `return` movements, refunds payment, once. |

Why `READ COMMITTED` + locks rather than `SERIALIZABLE`: the contended resources are known (a handful of rows), locking them in a fixed order is cheaper and gives deterministic behaviour, and every invariant is additionally protected by a constraint.

A bug found by the test suite while building this: with only `FOR UPDATE OF cart, inventory` in one query, a double-submitted checkout could create two orders because the second transaction reused its pre-lock view of the cart lines. The fix is to lock the cart row in its own statement first; see `tests/integration/checkout.test.ts` ("double-submitting the same checkout creates one order").

## 6. Indexes
Chosen for the access paths the application uses: FK columns used in joins (`order_items(product_id)`, `inventory_movements(product_id, created_at DESC)`, `orders(user_id, placed_at DESC)`), filters (`products(is_active, price)`, `orders(status)`, `supplier_orders(status)`), full-text search (`products` GIN on `to_tsvector`), and the unique/partial indexes above. See `schema-reference.md` for the complete list.

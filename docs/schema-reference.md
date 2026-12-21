# Relational schema reference (generated from the live database)

20 tables · 28 foreign keys · 50 CHECK constraints · 23 triggers · 55 indexes


## `cart_items`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| cart_id | bigint | NOT NULL |  | PK, FK → carts.id (CASCADE) |
| product_id | bigint | NOT NULL |  | PK, FK → products.id (CASCADE) |
| quantity | int | NOT NULL |  |  |
| added_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `cart_items_quantity_check`: `(((quantity >= 1) AND (quantity <= 99)))`

**Indexes**

- `cart_items_product_idx`: `public.cart_items USING btree (product_id)`

## `carts`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| user_id | bigint | NOT NULL |  | FK → users.id (CASCADE), UNIQUE |
| updated_at | timestamptz | NOT NULL | now() |  |

**Triggers**

- `trg_carts_customer_only` — BEFORE INSERT → `require_customer_role()`

**Indexes**

- `carts_user_id_key`: `public.carts USING btree (user_id)`

## `categories`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| name | varchar(80) | NOT NULL |  | UNIQUE |
| slug | varchar(80) | NOT NULL |  | UNIQUE |
| description | varchar(300) | yes |  |  |
| is_active | boolean | NOT NULL | true |  |

**CHECK constraints**

- `categories_slug_check`: `(((slug)::text ~ '^[a-z0-9]+(-[a-z0-9]+)*$'::text))`

**Indexes**

- `categories_name_key`: `public.categories USING btree (name)`
- `categories_slug_key`: `public.categories USING btree (slug)`

## `inventory`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| product_id | bigint | NOT NULL |  | PK, FK → products.id (CASCADE) |
| quantity_on_hand | int | NOT NULL | 0 |  |
| reorder_threshold | int | NOT NULL | 5 |  |
| reorder_quantity | int | NOT NULL | 20 |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `inventory_quantity_on_hand_check`: `((quantity_on_hand >= 0))`
- `inventory_reorder_quantity_check`: `((reorder_quantity > 0))`
- `inventory_reorder_threshold_check`: `((reorder_threshold >= 0))`

**Triggers**

- `trg_inventory_guard` — BEFORE UPDATE → `guard_inventory_direct_edit()`

## `inventory_movements`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| product_id | bigint | NOT NULL |  | FK → products.id (RESTRICT) |
| movement_type | movement_type | NOT NULL |  |  |
| quantity_change | int | NOT NULL |  |  |
| quantity_after | int | yes |  |  |
| order_id | bigint | yes |  | FK → orders.id (RESTRICT) |
| supplier_order_id | bigint | yes |  | FK → supplier_orders.id (RESTRICT) |
| note | varchar(300) | yes |  |  |
| created_by | bigint | yes |  | FK → users.id (SET NULL) |
| created_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `inventory_movements_quantity_change_check`: `((quantity_change <> 0))`
- `movement_adjustment_needs_note`: `(((movement_type <> 'adjustment'::movement_type) OR ((note IS NOT NULL) AND (length(btrim((note)::text)) > 0))))`
- `movement_sign_matches_type`: `((((movement_type = 'sale'::movement_type) AND (quantity_change < 0)) OR ((movement_type = ANY (ARRAY['purchase_receipt'::movement_type, 'return'::movement_type, 'initial_stock'::movement_type])) AND (quantity_change > 0)) OR (movement_type = 'adjustment'::movement_type)))`
- `movement_single_reference`: `((NOT ((order_id IS NOT NULL) AND (supplier_order_id IS NOT NULL))))`

**Triggers**

- `trg_movement_apply` — BEFORE INSERT → `apply_inventory_movement()`
- `trg_movements_immutable` — BEFORE DELETE OR UPDATE → `forbid_change()`

**Indexes**

- `inventory_movements_product_idx`: `public.inventory_movements USING btree (product_id, created_at DESC)`

## `newsletter_subscribers`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| email | varchar(254) | NOT NULL |  |  |
| created_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `newsletter_subscribers_email_check`: `(((email)::text ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'::text))`

**Indexes**

- `newsletter_email_lower_uq`: `public.newsletter_subscribers USING btree (lower((email)::text))`

## `order_items`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| order_id | bigint | NOT NULL |  | FK → orders.id (RESTRICT) |
| product_id | bigint | NOT NULL |  | FK → products.id (RESTRICT) |
| product_name | varchar(140) | NOT NULL |  |  |
| product_sku | varchar(40) | NOT NULL |  |  |
| unit_price | numeric(12,2) | NOT NULL |  |  |
| quantity | int | NOT NULL |  |  |

Composite UNIQUE: (order_id, product_id)

**CHECK constraints**

- `order_items_quantity_check`: `(((quantity > 0) AND (quantity <= 99)))`
- `order_items_unit_price_check`: `((unit_price >= (0)::numeric))`

**Triggers**

- `trg_order_items_no_delete` — BEFORE DELETE → `forbid_change()`
- `trg_order_items_no_update` — BEFORE UPDATE → `forbid_change()`

**Indexes**

- `order_items_order_id_product_id_key`: `public.order_items USING btree (order_id, product_id)`
- `order_items_product_idx`: `public.order_items USING btree (product_id)`

## `order_status_history`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| order_id | bigint | NOT NULL |  | FK → orders.id (RESTRICT) |
| from_status | order_status | yes |  |  |
| to_status | order_status | NOT NULL |  |  |
| changed_by | bigint | yes |  | FK → users.id (SET NULL) |
| changed_at | timestamptz | NOT NULL | now() |  |

**Indexes**

- `order_status_history_order_idx`: `public.order_status_history USING btree (order_id, changed_at)`

## `orders`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| order_number | varchar(24) | NOT NULL |  | UNIQUE |
| user_id | bigint | NOT NULL |  | FK → users.id (RESTRICT) |
| status | order_status | NOT NULL | 'pending'::order_status |  |
| subtotal | numeric(12,2) | NOT NULL |  |  |
| discount_amount | numeric(12,2) | NOT NULL | 0 |  |
| shipping_fee | numeric(12,2) | NOT NULL | 0 |  |
| total | numeric(12,2) | NOT NULL |  |  |
| promo_code_id | bigint | yes |  | FK → promo_codes.id (RESTRICT) |
| ship_recipient | varchar(120) | NOT NULL |  |  |
| ship_phone | varchar(30) | NOT NULL |  |  |
| ship_address_line | varchar(200) | NOT NULL |  |  |
| ship_city | varchar(80) | NOT NULL |  |  |
| ship_region | varchar(80) | yes |  |  |
| ship_postal_code | varchar(20) | yes |  |  |
| ship_country | varchar(80) | NOT NULL |  |  |
| placed_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `orders_discount_amount_check`: `((discount_amount >= (0)::numeric))`
- `orders_discount_le_subtotal`: `((discount_amount <= subtotal))`
- `orders_promo_needs_discount`: `(((promo_code_id IS NOT NULL) OR (discount_amount = (0)::numeric)))`
- `orders_shipping_fee_check`: `((shipping_fee >= (0)::numeric))`
- `orders_subtotal_check`: `((subtotal >= (0)::numeric))`
- `orders_total_arithmetic`: `((total = ((subtotal - discount_amount) + shipping_fee)))`
- `orders_total_check`: `((total >= (0)::numeric))`

**Triggers**

- `trg_orders_customer_only` — BEFORE INSERT → `require_customer_role()`
- `trg_orders_initial_status` — AFTER INSERT → `log_initial_order_status()`
- `trg_orders_no_delete` — BEFORE DELETE → `forbid_change()`
- `trg_orders_status_guard` — BEFORE UPDATE → `guard_order_status()`
- `trg_orders_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `orders_order_number_key`: `public.orders USING btree (order_number)`
- `orders_placed_idx`: `public.orders USING btree (placed_at)`
- `orders_status_idx`: `public.orders USING btree (status)`
- `orders_user_idx`: `public.orders USING btree (user_id, placed_at DESC)`

## `payments`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| order_id | bigint | NOT NULL |  | FK → orders.id (RESTRICT) |
| method | payment_method | NOT NULL |  |  |
| status | payment_status | NOT NULL | 'pending'::payment_status |  |
| amount | numeric(12,2) | NOT NULL |  |  |
| card_last4 | char(4) | yes |  |  |
| transaction_ref | varchar(40) | NOT NULL |  | UNIQUE |
| paid_at | timestamptz | yes |  |  |
| created_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `payments_amount_check`: `((amount >= (0)::numeric))`
- `payments_card_last4_check`: `(((card_last4 IS NULL) OR (card_last4 ~ '^[0-9]{4}$'::text)))`
- `payments_card_last4_only_card`: `(((method = 'card'::payment_method) OR (card_last4 IS NULL)))`
- `payments_paid_at_consistency`: `(((status = ANY (ARRAY['paid'::payment_status, 'refunded'::payment_status])) = (paid_at IS NOT NULL)))`

**Triggers**

- `trg_payments_no_delete` — BEFORE DELETE → `forbid_change()`
- `trg_payments_status_guard` — BEFORE UPDATE → `guard_payment_status()`

**Indexes**

- `payments_order_idx`: `public.payments USING btree (order_id)`
- `payments_transaction_ref_key`: `public.payments USING btree (transaction_ref)`

## `product_images`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| product_id | bigint | NOT NULL |  | FK → products.id (CASCADE) |
| url | varchar(500) | NOT NULL |  |  |
| alt_text | varchar(200) | NOT NULL | ''::character varying |  |
| sort_order | int | NOT NULL | 0 |  |
| is_primary | boolean | NOT NULL | false |  |

**CHECK constraints**

- `product_images_sort_order_check`: `((sort_order >= 0))`

**Indexes**

- `product_images_one_primary_uq`: `public.product_images USING btree (product_id) WHERE is_primary`
- `product_images_product_idx`: `public.product_images USING btree (product_id, sort_order)`

## `product_suppliers`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| product_id | bigint | NOT NULL |  | PK, FK → products.id (CASCADE) |
| supplier_id | bigint | NOT NULL |  | PK, FK → suppliers.id (RESTRICT) |
| unit_cost | numeric(12,2) | NOT NULL |  |  |
| is_preferred | boolean | NOT NULL | false |  |

**CHECK constraints**

- `product_suppliers_unit_cost_check`: `((unit_cost >= (0)::numeric))`

**Indexes**

- `product_suppliers_one_preferred_uq`: `public.product_suppliers USING btree (product_id) WHERE is_preferred`
- `product_suppliers_supplier_idx`: `public.product_suppliers USING btree (supplier_id)`

## `products`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| sku | varchar(40) | NOT NULL |  | UNIQUE |
| slug | varchar(140) | NOT NULL |  | UNIQUE |
| name | varchar(140) | NOT NULL |  |  |
| description | text | NOT NULL | ''::text |  |
| category_id | bigint | NOT NULL |  | FK → categories.id (RESTRICT) |
| price | numeric(12,2) | NOT NULL |  |  |
| unit_cost | numeric(12,2) | NOT NULL | 0 |  |
| specs | jsonb | NOT NULL | '{}'::jsonb |  |
| is_featured | boolean | NOT NULL | false |  |
| is_active | boolean | NOT NULL | true |  |
| created_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `products_name_check`: `((length(btrim((name)::text)) >= 2))`
- `products_price_check`: `((price >= (0)::numeric))`
- `products_slug_check`: `(((slug)::text ~ '^[a-z0-9]+(-[a-z0-9]+)*$'::text))`
- `products_specs_check`: `((jsonb_typeof(specs) = 'object'::text))`
- `products_unit_cost_check`: `((unit_cost >= (0)::numeric))`

**Triggers**

- `trg_product_inventory` — AFTER INSERT → `create_inventory_row()`
- `trg_products_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `products_active_price_idx`: `public.products USING btree (is_active, price)`
- `products_category_idx`: `public.products USING btree (category_id)`
- `products_search_idx`: `public.products USING gin (to_tsvector('simple'::regconfig, (((name)::text || ' '::text) || description)))`
- `products_sku_key`: `public.products USING btree (sku)`
- `products_slug_key`: `public.products USING btree (slug)`

## `promo_codes`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| code | varchar(40) | NOT NULL |  |  |
| description | varchar(200) | yes |  |  |
| discount_type | discount_type | NOT NULL |  |  |
| discount_value | numeric(12,2) | NOT NULL |  |  |
| max_discount_amount | numeric(12,2) | yes |  |  |
| min_order_amount | numeric(12,2) | NOT NULL | 0 |  |
| starts_at | timestamptz | NOT NULL | now() |  |
| expires_at | timestamptz | NOT NULL |  |  |
| max_total_uses | int | yes |  |  |
| max_uses_per_customer | int | yes |  |  |
| is_active | boolean | NOT NULL | true |  |
| created_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `promo_codes_code_check`: `((((code)::text = upper((code)::text)) AND ((code)::text ~ '^[A-Z0-9_-]{3,40}$'::text)))`
- `promo_codes_discount_value_check`: `((discount_value > (0)::numeric))`
- `promo_codes_max_discount_amount_check`: `(((max_discount_amount IS NULL) OR (max_discount_amount > (0)::numeric)))`
- `promo_codes_max_total_uses_check`: `(((max_total_uses IS NULL) OR (max_total_uses > 0)))`
- `promo_codes_max_uses_per_customer_check`: `(((max_uses_per_customer IS NULL) OR (max_uses_per_customer > 0)))`
- `promo_codes_min_order_amount_check`: `((min_order_amount >= (0)::numeric))`
- `promo_percentage_range`: `(((discount_type <> 'percentage'::discount_type) OR (discount_value <= (100)::numeric)))`
- `promo_window_valid`: `((expires_at > starts_at))`

**Triggers**

- `trg_promo_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `promo_codes_code_uq`: `public.promo_codes USING btree (code)`

## `promo_redemptions`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| promo_code_id | bigint | NOT NULL |  | FK → promo_codes.id (RESTRICT) |
| user_id | bigint | NOT NULL |  | FK → users.id (RESTRICT) |
| order_id | bigint | NOT NULL |  | FK → orders.id (RESTRICT), UNIQUE |
| discount_amount | numeric(12,2) | NOT NULL |  |  |
| redeemed_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `promo_redemptions_discount_amount_check`: `((discount_amount > (0)::numeric))`

**Triggers**

- `trg_redemption_enforce` — BEFORE INSERT → `enforce_promo_redemption()`
- `trg_redemptions_no_delete` — BEFORE DELETE → `forbid_change()`

**Indexes**

- `promo_redemptions_order_id_key`: `public.promo_redemptions USING btree (order_id)`
- `promo_redemptions_promo_idx`: `public.promo_redemptions USING btree (promo_code_id, user_id)`

## `sessions`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| user_id | bigint | NOT NULL |  | FK → users.id (CASCADE) |
| token_hash | char(64) | NOT NULL |  | UNIQUE |
| created_at | timestamptz | NOT NULL | now() |  |
| expires_at | timestamptz | NOT NULL |  |  |

**CHECK constraints**

- `sessions_expiry_after_create`: `((expires_at > created_at))`

**Indexes**

- `sessions_token_hash_key`: `public.sessions USING btree (token_hash)`
- `sessions_user_idx`: `public.sessions USING btree (user_id)`

## `supplier_order_items`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| supplier_order_id | bigint | NOT NULL |  | FK → supplier_orders.id (CASCADE) |
| product_id | bigint | NOT NULL |  | FK → products.id (RESTRICT) |
| quantity | int | NOT NULL |  |  |
| unit_cost | numeric(12,2) | NOT NULL |  |  |

Composite UNIQUE: (supplier_order_id, product_id)

**CHECK constraints**

- `supplier_order_items_quantity_check`: `(((quantity > 0) AND (quantity <= 100000)))`
- `supplier_order_items_unit_cost_check`: `((unit_cost >= (0)::numeric))`

**Triggers**

- `trg_supplier_items_guard` — BEFORE DELETE OR INSERT OR UPDATE → `guard_supplier_order_items()`

**Indexes**

- `supplier_order_items_product_idx`: `public.supplier_order_items USING btree (product_id)`
- `supplier_order_items_supplier_order_id_product_id_key`: `public.supplier_order_items USING btree (supplier_order_id, product_id)`

## `supplier_orders`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| supplier_id | bigint | NOT NULL |  | FK → suppliers.id (RESTRICT) |
| status | supplier_order_status | NOT NULL | 'draft'::supplier_order_status |  |
| expected_at | date | yes |  |  |
| ordered_at | timestamptz | yes |  |  |
| received_at | timestamptz | yes |  |  |
| received_by | bigint | yes |  | FK → users.id (SET NULL) |
| created_by | bigint | yes |  | FK → users.id (SET NULL) |
| notes | varchar(500) | yes |  |  |
| created_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `so_dates_order`: `(((received_at IS NULL) OR (ordered_at IS NULL) OR (received_at >= ordered_at)))`
- `so_ordered_consistency`: `(((status = 'draft'::supplier_order_status) OR (status = 'cancelled'::supplier_order_status) OR (ordered_at IS NOT NULL)))`
- `so_received_consistency`: `(((status = 'received'::supplier_order_status) = (received_at IS NOT NULL)))`

**Triggers**

- `trg_supplier_order_guard` — BEFORE UPDATE → `guard_supplier_order()`
- `trg_supplier_orders_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `supplier_orders_status_idx`: `public.supplier_orders USING btree (status)`
- `supplier_orders_supplier_idx`: `public.supplier_orders USING btree (supplier_id)`

## `suppliers`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| name | varchar(140) | NOT NULL |  | UNIQUE |
| contact_name | varchar(120) | yes |  |  |
| email | varchar(254) | NOT NULL |  |  |
| phone | varchar(30) | yes |  |  |
| address | varchar(300) | yes |  |  |
| lead_time_days | int | NOT NULL | 7 |  |
| is_active | boolean | NOT NULL | true |  |
| created_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `suppliers_email_check`: `(((email)::text ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'::text))`
- `suppliers_lead_time_days_check`: `(((lead_time_days >= 0) AND (lead_time_days <= 365)))`

**Triggers**

- `trg_suppliers_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `suppliers_name_key`: `public.suppliers USING btree (name)`

## `users`

| Column | Type | Null | Default | Keys |
|---|---|---|---|---|
| id | bigint | NOT NULL | identity | PK |
| email | varchar(254) | NOT NULL |  |  |
| password_hash | varchar(100) | NOT NULL |  |  |
| full_name | varchar(120) | NOT NULL |  |  |
| phone | varchar(30) | yes |  |  |
| role | user_role | NOT NULL | 'customer'::user_role |  |
| is_active | boolean | NOT NULL | true |  |
| created_at | timestamptz | NOT NULL | now() |  |
| updated_at | timestamptz | NOT NULL | now() |  |

**CHECK constraints**

- `users_email_format`: `(((email)::text ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'::text))`
- `users_full_name_check`: `((length(btrim((full_name)::text)) >= 2))`
- `users_phone_check`: `(((phone IS NULL) OR ((phone)::text ~ '^[0-9+()\-\s]{6,30}$'::text)))`

**Triggers**

- `trg_users_updated` — BEFORE UPDATE → `set_updated_at()`

**Indexes**

- `users_email_lower_uq`: `public.users USING btree (lower((email)::text))`

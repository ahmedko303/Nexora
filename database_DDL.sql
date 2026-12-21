-- =====================================================================
-- NEXORA — database_DDL.sql
-- PostgreSQL 14+ (developed and verified on 16)
-- Explicit schema: types, tables, constraints, indexes, triggers, views.
-- Apply with:  npm run db:migrate   (or psql -f database_DDL.sql)
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ---------------------------------------------------------------------
-- 1. ENUM TYPES (closed sets of states)
-- ---------------------------------------------------------------------
CREATE TYPE user_role              AS ENUM ('customer', 'admin');
CREATE TYPE order_status           AS ENUM ('pending', 'paid', 'processing', 'shipped', 'delivered', 'cancelled');
CREATE TYPE payment_status         AS ENUM ('pending', 'paid', 'failed', 'refunded');
CREATE TYPE payment_method         AS ENUM ('card', 'cash_on_delivery', 'bank_transfer');
CREATE TYPE supplier_order_status  AS ENUM ('draft', 'ordered', 'received', 'cancelled');
CREATE TYPE discount_type          AS ENUM ('percentage', 'fixed');
CREATE TYPE movement_type          AS ENUM ('purchase_receipt', 'sale', 'adjustment', 'return', 'initial_stock');

-- ---------------------------------------------------------------------
-- 2. GENERIC HELPER: keep updated_at fresh
-- ---------------------------------------------------------------------
CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END $$;

-- ---------------------------------------------------------------------
-- 3. USERS & SESSIONS
--    Roles are a two-value enum on users (customer/admin). A separate
--    roles table would hold two static rows and no extra attributes.
-- ---------------------------------------------------------------------
CREATE TABLE users (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email          VARCHAR(254) NOT NULL,
  password_hash  VARCHAR(100) NOT NULL,
  full_name      VARCHAR(120) NOT NULL CHECK (length(btrim(full_name)) >= 2),
  phone          VARCHAR(30)  CHECK (phone IS NULL OR phone ~ '^[0-9+()\-\s]{6,30}$'),
  role           user_role    NOT NULL DEFAULT 'customer',
  is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT users_email_format CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$')
);
-- Case-insensitive uniqueness: Ali@x.com and ali@x.com are the same account.
CREATE UNIQUE INDEX users_email_lower_uq ON users (lower(email));
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE sessions (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     BIGINT      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash  CHAR(64)    NOT NULL UNIQUE,          -- sha-256 of the cookie token
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at  TIMESTAMPTZ NOT NULL,
  CONSTRAINT sessions_expiry_after_create CHECK (expires_at > created_at)
);
CREATE INDEX sessions_user_idx ON sessions (user_id);

-- ---------------------------------------------------------------------
-- 4. CATALOG
-- ---------------------------------------------------------------------
CREATE TABLE categories (
  id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name         VARCHAR(80)  NOT NULL UNIQUE,
  slug         VARCHAR(80)  NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  description  VARCHAR(300),
  is_active    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE products (
  id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sku          VARCHAR(40)  NOT NULL UNIQUE,
  slug         VARCHAR(140) NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  name         VARCHAR(140) NOT NULL CHECK (length(btrim(name)) >= 2),
  description  TEXT         NOT NULL DEFAULT '',
  category_id  BIGINT       NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
  price        NUMERIC(12,2) NOT NULL CHECK (price >= 0),
  unit_cost    NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),   -- last known cost, used for valuation
  specs        JSONB        NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(specs) = 'object'),
  is_featured  BOOLEAN      NOT NULL DEFAULT FALSE,
  is_active    BOOLEAN      NOT NULL DEFAULT TRUE,                         -- archive instead of delete
  created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX products_category_idx ON products (category_id);
CREATE INDEX products_active_price_idx ON products (is_active, price);
CREATE INDEX products_search_idx ON products USING gin (to_tsvector('simple', name || ' ' || description));
CREATE TRIGGER trg_products_updated BEFORE UPDATE ON products
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE product_images (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id  BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  url         VARCHAR(500) NOT NULL,
  alt_text    VARCHAR(200) NOT NULL DEFAULT '',
  sort_order  INT NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
  is_primary  BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX product_images_product_idx ON product_images (product_id, sort_order);
CREATE UNIQUE INDEX product_images_one_primary_uq ON product_images (product_id) WHERE is_primary;

-- ---------------------------------------------------------------------
-- 5. SUPPLIERS
-- ---------------------------------------------------------------------
CREATE TABLE suppliers (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name          VARCHAR(140) NOT NULL UNIQUE,
  contact_name  VARCHAR(120),
  email         VARCHAR(254) NOT NULL CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  phone         VARCHAR(30),
  address       VARCHAR(300),
  lead_time_days INT NOT NULL DEFAULT 7 CHECK (lead_time_days BETWEEN 0 AND 365),
  is_active     BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_suppliers_updated BEFORE UPDATE ON suppliers
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- A product can be bought from several suppliers and a supplier sells many
-- products (M:N). unit_cost depends on the (product, supplier) pair.
CREATE TABLE product_suppliers (
  product_id   BIGINT NOT NULL REFERENCES products(id)  ON DELETE CASCADE,
  supplier_id  BIGINT NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
  unit_cost    NUMERIC(12,2) NOT NULL CHECK (unit_cost >= 0),
  is_preferred BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (product_id, supplier_id)
);
CREATE INDEX product_suppliers_supplier_idx ON product_suppliers (supplier_id);
CREATE UNIQUE INDEX product_suppliers_one_preferred_uq ON product_suppliers (product_id) WHERE is_preferred;

-- ---------------------------------------------------------------------
-- 6. INVENTORY (1:1 with products) AND THE MOVEMENT LEDGER
--    quantity_on_hand is only ever changed by inserting a row into
--    inventory_movements (see trigger below). The CHECK makes negative
--    stock impossible even under concurrent transactions.
-- ---------------------------------------------------------------------
CREATE TABLE inventory (
  product_id        BIGINT PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE,
  quantity_on_hand  INT NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
  reorder_threshold INT NOT NULL DEFAULT 5  CHECK (reorder_threshold >= 0),
  reorder_quantity  INT NOT NULL DEFAULT 20 CHECK (reorder_quantity > 0),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_movements (
  id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id         BIGINT NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
  movement_type      movement_type NOT NULL,
  quantity_change    INT NOT NULL CHECK (quantity_change <> 0),
  quantity_after     INT,                                   -- filled by trigger
  order_id           BIGINT,                                -- FK added after orders exist
  supplier_order_id  BIGINT,                                -- FK added after supplier_orders exist
  note               VARCHAR(300),
  created_by         BIGINT REFERENCES users(id) ON DELETE SET NULL,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT movement_single_reference CHECK (NOT (order_id IS NOT NULL AND supplier_order_id IS NOT NULL)),
  CONSTRAINT movement_sign_matches_type CHECK (
       (movement_type IN ('sale')                            AND quantity_change < 0)
    OR (movement_type IN ('purchase_receipt','return','initial_stock') AND quantity_change > 0)
    OR (movement_type = 'adjustment')
  ),
  CONSTRAINT movement_adjustment_needs_note CHECK (movement_type <> 'adjustment' OR (note IS NOT NULL AND length(btrim(note)) > 0))
);
CREATE INDEX inventory_movements_product_idx ON inventory_movements (product_id, created_at DESC);

-- Trigger: apply a movement to inventory and stamp quantity_after.
-- The UPDATE takes a row lock, so concurrent sales of the same product
-- serialize here; the CHECK on inventory rejects any sale that would
-- push stock below zero.
CREATE FUNCTION apply_inventory_movement() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE new_qty INT;
BEGIN
  PERFORM set_config('nexora.apply_movement', 'on', true);   -- transaction-local flag
  UPDATE inventory
     SET quantity_on_hand = quantity_on_hand + NEW.quantity_change,
         updated_at = now()
   WHERE product_id = NEW.product_id
   RETURNING quantity_on_hand INTO new_qty;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'No inventory row for product %', NEW.product_id USING ERRCODE = 'foreign_key_violation';
  END IF;
  PERFORM set_config('nexora.apply_movement', 'off', true);
  NEW.quantity_after := new_qty;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_movement_apply BEFORE INSERT ON inventory_movements
  FOR EACH ROW EXECUTE FUNCTION apply_inventory_movement();

-- Trigger: stock can't be edited directly, only through the ledger.
CREATE FUNCTION guard_inventory_direct_edit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.quantity_on_hand IS DISTINCT FROM OLD.quantity_on_hand
     AND coalesce(current_setting('nexora.apply_movement', true), 'off') <> 'on' THEN
    RAISE EXCEPTION 'quantity_on_hand can only change through inventory_movements'
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_inventory_guard BEFORE UPDATE ON inventory
  FOR EACH ROW EXECUTE FUNCTION guard_inventory_direct_edit();

-- Trigger: every product gets an inventory row.
CREATE FUNCTION create_inventory_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO inventory (product_id) VALUES (NEW.id) ON CONFLICT DO NOTHING;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_product_inventory AFTER INSERT ON products
  FOR EACH ROW EXECUTE FUNCTION create_inventory_row();

-- Movement rows are an audit ledger: no edits, no deletes.
CREATE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% on % is not allowed: historical records are immutable', TG_OP, TG_TABLE_NAME
    USING ERRCODE = 'restrict_violation';
END $$;
CREATE TRIGGER trg_movements_immutable BEFORE UPDATE OR DELETE ON inventory_movements
  FOR EACH ROW EXECUTE FUNCTION forbid_change();

-- ---------------------------------------------------------------------
-- 7. SUPPLIER ORDERS (purchase orders)
--    Totals are not stored: they are derived from items (3NF).
-- ---------------------------------------------------------------------
CREATE TABLE supplier_orders (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  supplier_id   BIGINT NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
  status        supplier_order_status NOT NULL DEFAULT 'draft',
  expected_at   DATE,
  ordered_at    TIMESTAMPTZ,
  received_at   TIMESTAMPTZ,
  received_by   BIGINT REFERENCES users(id) ON DELETE SET NULL,
  created_by    BIGINT REFERENCES users(id) ON DELETE SET NULL,
  notes         VARCHAR(500),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT so_received_consistency CHECK ((status = 'received') = (received_at IS NOT NULL)),
  CONSTRAINT so_ordered_consistency  CHECK (status = 'draft' OR status = 'cancelled' OR ordered_at IS NOT NULL),
  CONSTRAINT so_dates_order CHECK (received_at IS NULL OR ordered_at IS NULL OR received_at >= ordered_at)
);
CREATE INDEX supplier_orders_supplier_idx ON supplier_orders (supplier_id);
CREATE INDEX supplier_orders_status_idx ON supplier_orders (status);
CREATE TRIGGER trg_supplier_orders_updated BEFORE UPDATE ON supplier_orders
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE supplier_order_items (
  id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  supplier_order_id  BIGINT NOT NULL REFERENCES supplier_orders(id) ON DELETE CASCADE,
  product_id         BIGINT NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
  quantity           INT NOT NULL CHECK (quantity > 0 AND quantity <= 100000),
  unit_cost          NUMERIC(12,2) NOT NULL CHECK (unit_cost >= 0),
  UNIQUE (supplier_order_id, product_id)
);
CREATE INDEX supplier_order_items_product_idx ON supplier_order_items (product_id);

ALTER TABLE inventory_movements
  ADD CONSTRAINT movements_supplier_order_fk FOREIGN KEY (supplier_order_id)
  REFERENCES supplier_orders(id) ON DELETE RESTRICT;

-- State machine: draft -> ordered -> received ; draft/ordered -> cancelled.
-- 'received' and 'cancelled' are terminal, so a delivery can never be received twice.
-- Items are frozen once the order leaves draft.
CREATE FUNCTION guard_supplier_order() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status = NEW.status THEN
    IF OLD.status IN ('received','cancelled') AND (OLD.supplier_id <> NEW.supplier_id) THEN
      RAISE EXCEPTION 'Closed supplier orders cannot be modified' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NOT ( (OLD.status = 'draft'   AND NEW.status IN ('ordered','cancelled'))
        OR (OLD.status = 'ordered' AND NEW.status IN ('received','cancelled')) ) THEN
    RAISE EXCEPTION 'Illegal supplier order transition % -> %', OLD.status, NEW.status
      USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.status = 'received' AND NOT EXISTS (SELECT 1 FROM supplier_order_items WHERE supplier_order_id = NEW.id) THEN
    RAISE EXCEPTION 'Cannot receive a supplier order with no items' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_supplier_order_guard BEFORE UPDATE ON supplier_orders
  FOR EACH ROW EXECUTE FUNCTION guard_supplier_order();

CREATE FUNCTION guard_supplier_order_items() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE st supplier_order_status; so_id BIGINT;
BEGIN
  so_id := COALESCE(NEW.supplier_order_id, OLD.supplier_order_id);
  SELECT status INTO st FROM supplier_orders WHERE id = so_id;
  IF st IS NOT NULL AND st <> 'draft' THEN
    RAISE EXCEPTION 'Items can only be changed while the supplier order is a draft (current: %)', st
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN COALESCE(NEW, OLD);
END $$;
CREATE TRIGGER trg_supplier_items_guard BEFORE INSERT OR UPDATE OR DELETE ON supplier_order_items
  FOR EACH ROW EXECUTE FUNCTION guard_supplier_order_items();

-- ---------------------------------------------------------------------
-- 8. PROMO CODES
-- ---------------------------------------------------------------------
CREATE TABLE promo_codes (
  id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code                    VARCHAR(40) NOT NULL CHECK (code = upper(code) AND code ~ '^[A-Z0-9_-]{3,40}$'),
  description             VARCHAR(200),
  discount_type           discount_type NOT NULL,
  discount_value          NUMERIC(12,2) NOT NULL CHECK (discount_value > 0),
  max_discount_amount     NUMERIC(12,2) CHECK (max_discount_amount IS NULL OR max_discount_amount > 0),
  min_order_amount        NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (min_order_amount >= 0),
  starts_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at              TIMESTAMPTZ NOT NULL,
  max_total_uses          INT CHECK (max_total_uses IS NULL OR max_total_uses > 0),
  max_uses_per_customer   INT CHECK (max_uses_per_customer IS NULL OR max_uses_per_customer > 0),
  is_active               BOOLEAN NOT NULL DEFAULT TRUE,
  created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT promo_window_valid CHECK (expires_at > starts_at),
  CONSTRAINT promo_percentage_range CHECK (discount_type <> 'percentage' OR discount_value <= 100)
);
CREATE UNIQUE INDEX promo_codes_code_uq ON promo_codes (code);
CREATE TRIGGER trg_promo_updated BEFORE UPDATE ON promo_codes
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------
-- 9. CARTS
-- ---------------------------------------------------------------------
CREATE TABLE carts (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     BIGINT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,   -- one open cart per customer
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE cart_items (
  cart_id     BIGINT NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
  product_id  BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  quantity    INT NOT NULL CHECK (quantity BETWEEN 1 AND 99),
  added_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (cart_id, product_id)
);
CREATE INDEX cart_items_product_idx ON cart_items (product_id);

-- ---------------------------------------------------------------------
-- 10. CUSTOMER ORDERS
--     Shipping details are copied onto the order (what was entered at
--     checkout is a historical fact). Money columns are a deliberate,
--     documented snapshot guarded by CHECK constraints.
-- ---------------------------------------------------------------------
CREATE TABLE orders (
  id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_number        VARCHAR(24) NOT NULL UNIQUE,
  user_id             BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  status              order_status NOT NULL DEFAULT 'pending',
  subtotal            NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0),
  discount_amount     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
  shipping_fee        NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (shipping_fee >= 0),
  total               NUMERIC(12,2) NOT NULL CHECK (total >= 0),
  promo_code_id       BIGINT REFERENCES promo_codes(id) ON DELETE RESTRICT,
  ship_recipient      VARCHAR(120) NOT NULL,
  ship_phone          VARCHAR(30)  NOT NULL,
  ship_address_line   VARCHAR(200) NOT NULL,
  ship_city           VARCHAR(80)  NOT NULL,
  ship_region         VARCHAR(80),
  ship_postal_code    VARCHAR(20),
  ship_country        VARCHAR(80)  NOT NULL,
  placed_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT orders_discount_le_subtotal CHECK (discount_amount <= subtotal),
  CONSTRAINT orders_total_arithmetic CHECK (total = subtotal - discount_amount + shipping_fee),
  CONSTRAINT orders_promo_needs_discount CHECK (promo_code_id IS NOT NULL OR discount_amount = 0)
);
CREATE INDEX orders_user_idx ON orders (user_id, placed_at DESC);
CREATE INDEX orders_status_idx ON orders (status);
CREATE INDEX orders_placed_idx ON orders (placed_at);
CREATE TRIGGER trg_orders_updated BEFORE UPDATE ON orders
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

ALTER TABLE inventory_movements
  ADD CONSTRAINT movements_order_fk FOREIGN KEY (order_id)
  REFERENCES orders(id) ON DELETE RESTRICT;

CREATE TABLE order_items (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id      BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
  product_id    BIGINT NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
  product_name  VARCHAR(140) NOT NULL,           -- snapshot at purchase time
  product_sku   VARCHAR(40)  NOT NULL,           -- snapshot at purchase time
  unit_price    NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),   -- snapshot at purchase time
  quantity      INT NOT NULL CHECK (quantity > 0 AND quantity <= 99),
  UNIQUE (order_id, product_id)
);
CREATE INDEX order_items_product_idx ON order_items (product_id);

CREATE TABLE payments (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id        BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
  method          payment_method NOT NULL,
  status          payment_status NOT NULL DEFAULT 'pending',
  amount          NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
  card_last4      CHAR(4) CHECK (card_last4 IS NULL OR card_last4 ~ '^[0-9]{4}$'),
  transaction_ref VARCHAR(40) NOT NULL UNIQUE,    -- simulated gateway reference
  paid_at         TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT payments_paid_at_consistency CHECK ((status IN ('paid','refunded')) = (paid_at IS NOT NULL)),
  CONSTRAINT payments_card_last4_only_card CHECK (method = 'card' OR card_last4 IS NULL)
);
CREATE INDEX payments_order_idx ON payments (order_id);

CREATE TABLE promo_redemptions (
  id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  promo_code_id    BIGINT NOT NULL REFERENCES promo_codes(id) ON DELETE RESTRICT,
  user_id          BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  order_id         BIGINT NOT NULL UNIQUE REFERENCES orders(id) ON DELETE RESTRICT,  -- one code per order
  discount_amount  NUMERIC(12,2) NOT NULL CHECK (discount_amount > 0),
  redeemed_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX promo_redemptions_promo_idx ON promo_redemptions (promo_code_id, user_id);

CREATE TABLE order_status_history (
  id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id     BIGINT NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
  from_status  order_status,
  to_status    order_status NOT NULL,
  changed_by   BIGINT REFERENCES users(id) ON DELETE SET NULL,
  changed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX order_status_history_order_idx ON order_status_history (order_id, changed_at);

-- ---------------------------------------------------------------------
-- 11. ORDER-SIDE TRIGGERS
-- ---------------------------------------------------------------------

-- (a) Orders, order lines, payments and redemptions are never deleted.
CREATE TRIGGER trg_orders_no_delete BEFORE DELETE ON orders
  FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER trg_order_items_no_delete BEFORE DELETE ON order_items
  FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER trg_payments_no_delete BEFORE DELETE ON payments
  FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER trg_redemptions_no_delete BEFORE DELETE ON promo_redemptions
  FOR EACH ROW EXECUTE FUNCTION forbid_change();

-- (b) Purchased lines are a frozen snapshot: only inserts are allowed.
CREATE TRIGGER trg_order_items_no_update BEFORE UPDATE ON order_items
  FOR EACH ROW EXECUTE FUNCTION forbid_change();

-- (c) Order status state machine + automatic history.
--     pending -> paid | processing | cancelled
--     paid -> processing | cancelled ; processing -> shipped | cancelled
--     shipped -> delivered ; delivered / cancelled are terminal.
CREATE FUNCTION guard_order_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status <> OLD.status THEN
    IF NOT (
         (OLD.status = 'pending'    AND NEW.status IN ('paid','processing','cancelled'))
      OR (OLD.status = 'paid'       AND NEW.status IN ('processing','cancelled'))
      OR (OLD.status = 'processing' AND NEW.status IN ('shipped','cancelled'))
      OR (OLD.status = 'shipped'    AND NEW.status = 'delivered')
    ) THEN
      RAISE EXCEPTION 'Illegal order status transition % -> %', OLD.status, NEW.status
        USING ERRCODE = 'check_violation';
    END IF;
    INSERT INTO order_status_history (order_id, from_status, to_status, changed_by)
    VALUES (NEW.id, OLD.status, NEW.status,
            NULLIF(current_setting('nexora.actor_id', true), '')::BIGINT);
  END IF;
  -- Money and ownership of a placed order are immutable.
  IF NEW.subtotal <> OLD.subtotal OR NEW.discount_amount <> OLD.discount_amount
     OR NEW.shipping_fee <> OLD.shipping_fee OR NEW.total <> OLD.total
     OR NEW.user_id <> OLD.user_id OR NEW.promo_code_id IS DISTINCT FROM OLD.promo_code_id THEN
    RAISE EXCEPTION 'Order amounts, owner and promo code cannot be changed after placement'
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_orders_status_guard BEFORE UPDATE ON orders
  FOR EACH ROW EXECUTE FUNCTION guard_order_status();

CREATE FUNCTION log_initial_order_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO order_status_history (order_id, from_status, to_status, changed_by, changed_at)
  VALUES (NEW.id, NULL, NEW.status, NEW.user_id, NEW.placed_at);
  RETURN NEW;
END $$;
CREATE TRIGGER trg_orders_initial_status AFTER INSERT ON orders
  FOR EACH ROW EXECUTE FUNCTION log_initial_order_status();

-- (d) Payment status: refunded only after paid; terminal states are final.
CREATE FUNCTION guard_payment_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status <> OLD.status AND NOT (
       (OLD.status = 'pending' AND NEW.status IN ('paid','failed'))
    OR (OLD.status = 'paid'    AND NEW.status = 'refunded')
  ) THEN
    RAISE EXCEPTION 'Illegal payment status transition % -> %', OLD.status, NEW.status
      USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.amount <> OLD.amount OR NEW.order_id <> OLD.order_id THEN
    RAISE EXCEPTION 'Payment amount and order cannot be changed' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_payments_status_guard BEFORE UPDATE ON payments
  FOR EACH ROW EXECUTE FUNCTION guard_payment_status();

-- (e) Promo redemption limits enforced in the database.
--     Locks the promo row so two checkouts cannot both take the last use.
CREATE FUNCTION enforce_promo_redemption() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p promo_codes%ROWTYPE; total_used INT; user_used INT; ord_subtotal NUMERIC; ord_placed TIMESTAMPTZ;
BEGIN
  SELECT * INTO p FROM promo_codes WHERE id = NEW.promo_code_id FOR UPDATE;
  SELECT subtotal, placed_at INTO ord_subtotal, ord_placed FROM orders WHERE id = NEW.order_id;
  IF NOT p.is_active THEN
    RAISE EXCEPTION 'Promo code % is inactive', p.code USING ERRCODE = 'check_violation';
  END IF;
  IF ord_placed < p.starts_at OR ord_placed > p.expires_at THEN
    RAISE EXCEPTION 'Promo code % is outside its validity window', p.code USING ERRCODE = 'check_violation';
  END IF;
  IF ord_subtotal < p.min_order_amount THEN
    RAISE EXCEPTION 'Order does not meet the minimum amount for promo code %', p.code USING ERRCODE = 'check_violation';
  END IF;
  IF p.max_total_uses IS NOT NULL THEN
    SELECT count(*) INTO total_used FROM promo_redemptions WHERE promo_code_id = p.id;
    IF total_used >= p.max_total_uses THEN
      RAISE EXCEPTION 'Promo code % has reached its usage limit', p.code USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  IF p.max_uses_per_customer IS NOT NULL THEN
    SELECT count(*) INTO user_used FROM promo_redemptions WHERE promo_code_id = p.id AND user_id = NEW.user_id;
    IF user_used >= p.max_uses_per_customer THEN
      RAISE EXCEPTION 'Promo code % was already used the maximum number of times by this customer', p.code
        USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_redemption_enforce BEFORE INSERT ON promo_redemptions
  FOR EACH ROW EXECUTE FUNCTION enforce_promo_redemption();

-- (f) Customers only: admin accounts never own carts/orders.
CREATE FUNCTION require_customer_role() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT role FROM users WHERE id = NEW.user_id) <> 'customer' THEN
    RAISE EXCEPTION 'Only customer accounts can own carts and orders' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_carts_customer_only BEFORE INSERT ON carts
  FOR EACH ROW EXECUTE FUNCTION require_customer_role();
CREATE TRIGGER trg_orders_customer_only BEFORE INSERT ON orders
  FOR EACH ROW EXECUTE FUNCTION require_customer_role();

-- ---------------------------------------------------------------------
-- 11b. NEWSLETTER (marketing opt-in; no account needed)
-- ---------------------------------------------------------------------
CREATE TABLE newsletter_subscribers (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email       VARCHAR(254) NOT NULL CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX newsletter_email_lower_uq ON newsletter_subscribers (lower(email));

-- ---------------------------------------------------------------------
-- 12. VIEWS (derived data — never stored, so it can never drift)
-- ---------------------------------------------------------------------
CREATE VIEW v_order_item_totals AS
SELECT oi.*, (oi.unit_price * oi.quantity)::NUMERIC(12,2) AS line_total
FROM order_items oi;

CREATE VIEW v_supplier_order_totals AS
SELECT so.id AS supplier_order_id,
       COALESCE(SUM(i.quantity * i.unit_cost), 0)::NUMERIC(12,2) AS total_cost,
       COALESCE(SUM(i.quantity), 0)::INT AS total_units,
       COUNT(i.id)::INT AS line_count
FROM supplier_orders so
LEFT JOIN supplier_order_items i ON i.supplier_order_id = so.id
GROUP BY so.id;

CREATE VIEW v_inventory_status AS
SELECT p.id AS product_id, p.sku, p.name, p.category_id, p.is_active,
       inv.quantity_on_hand, inv.reorder_threshold, inv.reorder_quantity,
       (inv.quantity_on_hand <= inv.reorder_threshold) AS is_low_stock,
       (inv.quantity_on_hand = 0) AS is_out_of_stock,
       (inv.quantity_on_hand * p.unit_cost)::NUMERIC(14,2) AS stock_value_at_cost,
       (inv.quantity_on_hand * p.price)::NUMERIC(14,2)     AS stock_value_at_retail
FROM products p JOIN inventory inv ON inv.product_id = p.id;

#!/usr/bin/env python3
"""
Generates ../database_DML.sql (demo data) and ../website/public/products/*.svg

The simulation replays ~60 days of store activity in chronological order so that every
business rule holds (stock never negative, promo limits respected, order totals exact).
The generated SQL is plain INSERT/UPDATE statements that run through the same triggers
as the live application. Dates are relative to now(), so the demo is always "recent".

Run:  python3 tools/generate_dml.py
"""
import os, random, re
from collections import defaultdict
from catalog_data import *
from product_art import render

random.seed(2026)
ROOT = os.path.join(os.path.dirname(__file__), "..")
DAY = 1440

def slugify(s): return re.sub(r"(^-|-$)", "", re.sub(r"[^a-z0-9]+", "-", s.lower()))
def q(s): return "NULL" if s is None else "'" + str(s).replace("'", "''") + "'"
def ts(m): return f"(now() - interval '{int(m)} minutes')"
def cents(x): return int(round(x * 100))
def dec(c): return f"{c/100:.2f}"
def pid(sku): return f"(SELECT id FROM products WHERE sku = {q(sku)})"
def uid(email): return f"(SELECT id FROM users WHERE email = {q(email)})"
def oid(num): return f"(SELECT id FROM orders WHERE order_number = {q(num)})"
def pcid(code): return f"(SELECT id FROM promo_codes WHERE code = {q(code)})"

ADMINS = [("admin@nexora.test", "Layla Haddad", "+20 100 555 0101"), ("inventory@nexora.test", "Sam Reyes", "+20 100 555 0102")]
CUSTOMERS = [
    ("customer@nexora.test", "Omar Hassan", "+20 100 555 0201", "14 Fouad St", "Alexandria", "Alexandria Governorate", "21500", "Egypt", 88),
    ("laila@nexora.test", "Laila Mostafa", "+20 101 555 0202", "7 Tahrir Sq", "Cairo", "Cairo Governorate", "11511", "Egypt", 86),
    ("youssef@nexora.test", "Youssef Adel", "+49 151 5550 0203", "Kantstrasse 88", "Berlin", "Berlin", "10627", "Germany", 84),
    ("nour@nexora.test", "Nour Khaled", "+971 50 555 0204", "Marina Walk 12", "Dubai", "Dubai", "00000", "United Arab Emirates", 83),
    ("karim@nexora.test", "Karim Fathy", "+1 415 555 0205", "221 Mission St", "San Francisco", "CA", "94105", "United States", 82),
    ("salma@nexora.test", "Salma Ibrahim", "+44 7700 900206", "9 Orchard Lane", "Manchester", "England", "M1 4BT", "United Kingdom", 80),
    ("mariam@nexora.test", "Mariam Tarek", "+20 102 555 0207", "30 Gleem Ave", "Alexandria", "Alexandria Governorate", "21500", "Egypt", 78),
    ("ahmed@nexora.test", "Ahmed Samir", "+1 416 555 0208", "100 King St W", "Toronto", "ON", "M5X 1A9", "Canada", 76),
]

# ---------------------------------------------------------------- promo codes
# code, desc, type, value, max_discount, min_order, starts (days ago, may be negative=future), expires (days ago), max_total, per_customer, active
PROMOS = [
    ("WELCOME10", "10% off your first order", "percentage", 10, 40, 50, 100, -80, None, 1, True),
    ("NEXORA25", "$25 off orders over $200", "fixed", 25, None, 200, 100, -80, 50, 2, True),
    ("BLACKFRIDAY", "Black Friday: 20% off (max $100)", "percentage", 20, 100, 30, 31, 20, None, 1, True),
    ("SUMMER15", "Summer sale 15% off", "percentage", 15, None, 0, 190, 120, None, None, True),
    ("FLASH5", "Flash offer: 5% off, first 3 customers", "percentage", 5, None, 0, 45, -10, 3, 1, True),
    ("VIP30", "VIP members: 30% off (paused)", "percentage", 30, 150, 100, 60, -60, 20, 1, True),   # deactivated at the end
    ("NEWYEAR27", "New year launch: $40 off over $300", "fixed", 40, None, 300, -10, -40, 100, 1, True),
]

# ---------------------------------------------------------------- build catalogue
prod = {}
for p in PRODUCTS:
    sku, name, ci, price, cost, art, accent, target, thr, rq, feat, sup, desc, specs = p
    prod[sku] = dict(sku=sku, name=name, ci=ci, price=cents(price), cost=cents(cost), art=art, accent=accent, target=target, thr=thr,
                     rq=rq, feat=feat, sup=sup, desc=desc, specs=specs, slug=slugify(name))

# ---------------------------------------------------------------- events
events = []
seq = 0
def ev(t, kind, **data):
    global seq; seq += 1
    events.append(dict(t=t, seq=seq, kind=kind, **data))

OPENING = 75 * DAY
LOW_NO_RECEIPT = {"NX-KB-005", "NX-HP-009", "NX-MN-014", "NX-SD-025", "NX-NT-032"}

# --- supplier orders: (supplier idx, status, created days ago, expected days (from created), received days ago, items[(sku, qty)], notes)
SUPPLIER_ORDERS = [
    (0, "received", 62, 10, 53, [("NX-MS-001", 30), ("NX-KB-006", 25), ("NX-AC-017", 40), ("NX-AC-020", 100)], "Quarterly peripherals restock"),
    (2, "received", 38, 14, 25, [("NX-HP-010", 20), ("NX-HP-011", 30), ("NX-HP-012", 15)], "Audio restock"),
    (3, "received", 20, 12, 8, [("NX-NT-031", 20), ("NX-NT-033", 20), ("NX-NT-034", 30)], "Networking restock"),
    (1, "ordered", 18, 21, None, [("NX-MN-014", 10), ("NX-MN-013", 8)], "Low stock: 4K monitor"),
    (4, "ordered", 5, 14, None, [("NX-WS-026", 10), ("NX-WS-028", 15)], "Chairs and monitor arms"),
    (5, "draft", 1, 9, None, [("NX-SD-025", 40), ("NX-SD-023", 30)], "LED strip is sold out - reorder"),
    (0, "cancelled", 30, 10, None, [("NX-KC-008", 40)], "Cancelled: supplier discontinued the colourway"),
    (2, "ordered", 4, 14, None, [("NX-HP-009", 20)], "Low stock: flagship ANC headphones"),
]
for i, (sup, status, created, exp_days, recv, items, notes) in enumerate(SUPPLIER_ORDERS, 1):
    for sku, _ in items:
        if status == "received": assert sku not in LOW_NO_RECEIPT, sku
    ev(created * DAY, "so_create", n=i, sup=sup, status=status, exp=exp_days, recv=recv, items=items, notes=notes)
    if status == "received":
        ev(recv * DAY, "so_receive", n=i, sup=sup, items=items)

# --- manual adjustments (days ago, sku, change, note)
for d, sku, ch, note in [(20, "NX-KB-006", -2, "Two units damaged in storage"), (33, "NX-MP-003", 3, "Stock count correction after audit"), (9, "NX-HP-011", -1, "Unit used for demo table")]:
    ev(d * DAY, "adjust", sku=sku, change=ch, note=note)

# --- customer orders
weights = {sku: (3 if p["feat"] else 1) * random.choice([1, 1, 2]) for sku, p in prod.items()}
skus = list(prod)
used_total = defaultdict(int); used_by = defaultdict(int)
promo_by_code = {p[0]: p for p in PROMOS}
orders = []
first_order_done = set()

def pick_items():
    k = random.choices([1, 2, 3, 4], [4, 4, 2, 1])[0]
    chosen = []
    while len(chosen) < k:
        s = random.choices(skus, [weights[x] for x in skus])[0]
        if s not in [c[0] for c in chosen]: chosen.append((s, random.choices([1, 2, 3], [7, 2, 1])[0]))
    return chosen

ages = sorted([random.uniform(0.05, 61.5) * DAY for _ in range(52)] + [random.uniform(0.02, 3.2) * DAY for _ in range(16)], reverse=True)
cancel_budget = {"card": 3, "cod": 1, "bank": 2}
for n, age in enumerate(ages, 1):
    cust = random.choice(CUSTOMERS)
    items = pick_items()
    sub = sum(prod[s]["price"] * q_ for s, q_ in items)
    method = random.choices(["card", "cod", "bank"], [64, 22, 14])[0]
    # promo selection (mirrors the DB rules)
    promo = None; disc = 0
    placed_days = age / DAY
    for code in random.sample(list(promo_by_code), len(promo_by_code)):
        c = promo_by_code[code]
        _, _, typ, val, maxd, mino, starts, expires, mtot, mcust, active = c
        if not (-expires + 0 <= 0 and True): pass
        if not (placed_days <= starts and placed_days >= expires): continue
        if sub < cents(mino): continue
        if mtot is not None and used_total[code] >= mtot: continue
        if mcust is not None and used_by[(code, cust[0])] >= mcust: continue
        want = {"WELCOME10": cust[0] not in first_order_done, "NEXORA25": sub >= 20000 and random.random() < .7,
                "BLACKFRIDAY": random.random() < .55, "FLASH5": random.random() < .5, "VIP30": random.random() < .6 and cust[0] in ("laila@nexora.test", "karim@nexora.test"),
                "NEWYEAR27": False, "SUMMER15": False}[code]
        if not want: continue
        d = round(sub * val / 100) if typ == "percentage" else cents(val)
        if maxd is not None: d = min(d, cents(maxd))
        d = min(d, sub)
        if d <= 0: continue
        promo, disc = code, d; break
    first_order_done.add(cust[0])
    if promo: used_total[promo] += 1; used_by[(promo, cust[0])] += 1
    ship = 0 if sub >= 15000 else 999
    o = dict(n=n, num=f"NX-DEMO-{n:04d}", cust=cust, items=items, sub=sub, disc=disc, ship=ship, total=sub - disc + ship, promo=promo, method=method, age=age)
    # timeline (minutes after placing)
    steps = []   # (offset, status)
    if method == "card": steps = [(2, "paid"), (360, "processing"), (1500, "shipped"), (4400, "delivered")]
    elif method == "cod": steps = [(2, "processing"), (1500, "shipped"), (4500, "delivered")]
    else: steps = [(1500, "paid"), (1800, "processing"), (3000, "shipped"), (6000, "delivered")]
    cancel = None
    if age > 5 * DAY and cancel_budget[method] > 0 and n % 4 == 0:
        cancel_budget[method] -= 1
        if method == "card": cancel = (300, steps[:1])
        elif method == "cod": cancel = (600, steps[:1])
        else: cancel = (4000, [])
    if cancel:
        off, keep = cancel; o["steps"] = [s for s in keep if s[0] < off]; o["cancel_at"] = off
        ev(age - off, "cancel", num=o["num"], items=items, method=method, cust=cust)
    else:
        o["steps"] = [s for s in steps if s[0] <= age]; o["cancel_at"] = None
    orders.append(o)
    ev(age, "order", o=o)

# --- stock simulation to derive opening stock
delta = defaultdict(list)     # sku -> [change in chronological order]
for e in sorted(events, key=lambda e: (-e["t"], e["seq"])):
    if e["kind"] == "order":
        for s, q_ in e["o"]["items"]: delta[s].append(-q_)
    elif e["kind"] == "cancel":
        for s, q_ in e["items"]: delta[s].append(q_)
    elif e["kind"] == "so_receive":
        for s, q_ in e["items"]: delta[s].append(q_)
    elif e["kind"] == "adjust": delta[e["sku"]].append(e["change"])
opening = {}
for sku, p in prod.items():
    run = 0; low = 0
    for d in delta[sku]:
        run += d; low = min(low, run)
    opening[sku] = max(p["target"] - run, -low)
FINAL = {sku: opening[sku] + sum(delta[sku]) for sku in prod}
for sku in LOW_NO_RECEIPT: assert FINAL[sku] == prod[sku]["target"], (sku, FINAL[sku])

# ================================================================ emit SQL
out = []
w = out.append
w("""-- =====================================================================
-- NEXORA — database_DML.sql  (DEMO DATA — development only)
-- Generated by tools/generate_dml.py. Run AFTER database_DDL.sql on an empty database:
--     psql -d nexora -v ON_ERROR_STOP=1 -f database_DML.sql
-- Dates are relative to now(). All rows pass through the real triggers/constraints.
-- Demo credentials are listed in README.md. They are NOT for production use.
-- =====================================================================
BEGIN;
""")
w("-- ---------- categories")
for name, slug, desc in CATEGORIES:
    w(f"INSERT INTO categories (name, slug, description) VALUES ({q(name)}, {q(slug)}, {q(desc)});")
w("\n-- ---------- suppliers")
for name, contact, email, phone, addr, lead in SUPPLIERS:
    w(f"INSERT INTO suppliers (name, contact_name, email, phone, address, lead_time_days) VALUES ({q(name)}, {q(contact)}, {q(email)}, {q(phone)}, {q(addr)}, {lead});")
w("\n-- ---------- users (bcrypt hashes, cost 12)")
for email, name, phone in ADMINS:
    w(f"INSERT INTO users (email, password_hash, full_name, phone, role, created_at) VALUES ({q(email)}, {q(ADMIN_HASH)}, {q(name)}, {q(phone)}, 'admin', {ts(95*DAY)});")
for c in CUSTOMERS:
    w(f"INSERT INTO users (email, password_hash, full_name, phone, role, created_at) VALUES ({q(c[0])}, {q(CUSTOMER_HASH)}, {q(c[1])}, {q(c[2])}, 'customer', {ts(c[8]*DAY)});")
w("\n-- ---------- products (an inventory row is created automatically by trigger)")
for sku, p in prod.items():
    import json
    w(f"INSERT INTO products (sku, slug, name, description, category_id, price, unit_cost, specs, is_featured, created_at) VALUES "
      f"({q(sku)}, {q(p['slug'])}, {q(p['name'])}, {q(p['desc'])}, (SELECT id FROM categories WHERE slug = {q(CATEGORIES[p['ci']][1])}), "
      f"{dec(p['price'])}, {dec(p['cost'])}, {q(json.dumps(p['specs']))}::jsonb, {'TRUE' if p['feat'] else 'FALSE'}, {ts(OPENING + 2*DAY - (list(prod).index(sku))*60)});")
    w(f"UPDATE inventory SET reorder_threshold = {p['thr']}, reorder_quantity = {p['rq']} WHERE product_id = {pid(sku)};")
    w(f"INSERT INTO product_images (product_id, url, alt_text, is_primary) VALUES ({pid(sku)}, {q('/products/' + p['slug'] + '.svg')}, {q(p['name'])}, TRUE);")
w("\n-- ---------- which supplier sells which product (preferred supplier = the one used for reorders)")
for sku, p in prod.items():
    w(f"INSERT INTO product_suppliers (product_id, supplier_id, unit_cost, is_preferred) VALUES ({pid(sku)}, (SELECT id FROM suppliers WHERE name = {q(SUPPLIERS[p['sup']][0])}), {dec(p['cost'])}, TRUE);")
# a few secondary supplier relationships (M:N demo)
for sku, sup in [("NX-MS-001", 5), ("NX-AC-019", 3), ("NX-HP-011", 0), ("NX-AC-021", 5), ("NX-NT-034", 0)]:
    w(f"INSERT INTO product_suppliers (product_id, supplier_id, unit_cost, is_preferred) VALUES ({pid(sku)}, (SELECT id FROM suppliers WHERE name = {q(SUPPLIERS[sup][0])}), {dec(int(prod[sku]['cost'] * 1.06))}, FALSE);")

w("\n-- ---------- promo codes")
for code, desc, typ, val, maxd, mino, starts, expires, mtot, mcust, active in PROMOS:
    w(f"INSERT INTO promo_codes (code, description, discount_type, discount_value, max_discount_amount, min_order_amount, starts_at, expires_at, max_total_uses, max_uses_per_customer, is_active) VALUES "
      f"({q(code)}, {q(desc)}, '{typ}', {val}, {q(maxd) if maxd is None else maxd}, {mino}, {ts(starts*DAY)}, {ts(expires*DAY)}, {'NULL' if mtot is None else mtot}, {'NULL' if mcust is None else mcust}, TRUE);")

w("\n-- ---------- opening stock (ledger entries; the trigger fills inventory.quantity_on_hand)")
for sku in prod:
    if opening[sku] > 0:
        w(f"INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note, created_by, created_at) VALUES "
          f"({pid(sku)}, 'initial_stock', {opening[sku]}, 'Opening stock', {uid(ADMINS[0][0])}, {ts(OPENING)});")

w("\n-- =====================  CHRONOLOGICAL ACTIVITY  =====================")
admin1, admin2 = ADMINS[0][0], ADMINS[1][0]
def status_update(num, st, t, by):
    w(f"UPDATE orders SET status = '{st}' WHERE id = {oid(num)};")
    w(f"UPDATE order_status_history SET changed_at = {ts(t)}, changed_by = {uid(by)} WHERE order_id = {oid(num)} AND to_status = '{st}';")

for e in sorted(events, key=lambda e: (-e["t"], e["seq"])):
    k = e["kind"]
    if k == "so_create":
        sup = SUPPLIERS[e["sup"]][0]; created = e["t"]
        exp = f"(current_date - {e['n'] and 0} + {0})"
        exp_date = f"(({ts(created)})::date + {e['exp']})"
        w(f"\n-- supplier order #{e['n']} ({e['status']}) — {e['notes']}")
        w(f"INSERT INTO supplier_orders (supplier_id, expected_at, notes, created_by, created_at) VALUES ((SELECT id FROM suppliers WHERE name = {q(sup)}), {exp_date}, {q(e['notes'])}, {uid(admin2)}, {ts(created)});")
        so = f"(SELECT id FROM supplier_orders WHERE notes = {q(e['notes'])})"
        for sku, qty in e["items"]:
            w(f"INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost) VALUES ({so}, {pid(sku)}, {qty}, {dec(prod[sku]['cost'])});")
        if e["status"] in ("ordered", "received"):
            w(f"UPDATE supplier_orders SET status = 'ordered', ordered_at = {ts(created - 30)} WHERE id = {so};")
        if e["status"] == "cancelled":
            w(f"UPDATE supplier_orders SET status = 'cancelled' WHERE id = {so};")
    elif k == "so_receive":
        notes = SUPPLIER_ORDERS[e["n"] - 1][6]; so = f"(SELECT id FROM supplier_orders WHERE notes = {q(notes)})"
        for sku, qty in e["items"]:
            w(f"INSERT INTO inventory_movements (product_id, movement_type, quantity_change, supplier_order_id, note, created_by, created_at) VALUES "
              f"({pid(sku)}, 'purchase_receipt', {qty}, {so}, 'Supplier order received', {uid(admin2)}, {ts(e['t'])});")
        w(f"UPDATE supplier_orders SET status = 'received', received_at = {ts(e['t'])}, received_by = {uid(admin2)} WHERE id = {so};")
    elif k == "adjust":
        w(f"INSERT INTO inventory_movements (product_id, movement_type, quantity_change, note, created_by, created_at) VALUES "
          f"({pid(e['sku'])}, 'adjustment', {e['change']}, {q(e['note'])}, {uid(admin2)}, {ts(e['t'])});")
    elif k == "order":
        o = e["o"]; c = o["cust"]; t0 = o["age"]; num = o["num"]
        w(f"\n-- order {num}: {c[1]}, {o['method']}" + (f", promo {o['promo']}" if o['promo'] else ""))
        w(f"INSERT INTO orders (order_number, user_id, status, subtotal, discount_amount, shipping_fee, total, promo_code_id, ship_recipient, ship_phone, ship_address_line, ship_city, ship_region, ship_postal_code, ship_country, placed_at) VALUES "
          f"({q(num)}, {uid(c[0])}, 'pending', {dec(o['sub'])}, {dec(o['disc'])}, {dec(o['ship'])}, {dec(o['total'])}, {pcid(o['promo']) if o['promo'] else 'NULL'}, "
          f"{q(c[1])}, {q(c[2])}, {q(c[3])}, {q(c[4])}, {q(c[5])}, {q(c[6])}, {q(c[7])}, {ts(t0)});")
        for sku, qty in o["items"]:
            p = prod[sku]
            w(f"INSERT INTO order_items (order_id, product_id, product_name, product_sku, unit_price, quantity) VALUES ({oid(num)}, {pid(sku)}, {q(p['name'])}, {q(sku)}, {dec(p['price'])}, {qty});")
            w(f"INSERT INTO inventory_movements (product_id, movement_type, quantity_change, order_id, note, created_by, created_at) VALUES ({pid(sku)}, 'sale', {-qty}, {oid(num)}, {q('Order ' + num)}, {uid(c[0])}, {ts(t0)});")
        if o["promo"]:
            w(f"INSERT INTO promo_redemptions (promo_code_id, user_id, order_id, discount_amount, redeemed_at) VALUES ({pcid(o['promo'])}, {uid(c[0])}, {oid(num)}, {dec(o['disc'])}, {ts(t0)});")
        paid_off = next((off for off, st in o["steps"] if st == "paid"), None)
        delivered_off = next((off for off, st in o["steps"] if st == "delivered"), None)
        m = o["method"]
        pay_ref = f"{ {'card': 'SIM', 'cod': 'COD', 'bank': 'BNK'}[m] }-{num[-4:]}{random.randint(100000, 999999)}"
        card_last4 = random.choice(["4242", "1881", "0005", "3782"]) if m == "card" else None
        method_sql = {"card": "card", "cod": "cash_on_delivery", "bank": "bank_transfer"}[m]
        if m == "card" and paid_off is not None:
            w(f"INSERT INTO payments (order_id, method, status, amount, card_last4, transaction_ref, paid_at, created_at) VALUES ({oid(num)}, 'card', 'paid', {dec(o['total'])}, {q(card_last4)}, {q(pay_ref)}, {ts(t0 - paid_off)}, {ts(t0 - paid_off)});")
        elif m == "card":   # cancelled before the 2-minute mark cannot happen; keep pending
            w(f"INSERT INTO payments (order_id, method, status, amount, card_last4, transaction_ref, created_at) VALUES ({oid(num)}, 'card', 'pending', {dec(o['total'])}, {q(card_last4)}, {q(pay_ref)}, {ts(t0)});")
        else:
            w(f"INSERT INTO payments (order_id, method, status, amount, transaction_ref, created_at) VALUES ({oid(num)}, '{method_sql}', 'pending', {dec(o['total'])}, {q(pay_ref)}, {ts(t0)});")
        for off, st in o["steps"]:
            by = c[0] if st in ("paid",) and m == "card" else (admin1 if st != "paid" else admin2)
            if st == "paid" and m == "bank":
                w(f"UPDATE payments SET status = 'paid', paid_at = {ts(t0 - off)} WHERE order_id = {oid(num)};")
            if st == "delivered" and m == "cod":
                w(f"UPDATE payments SET status = 'paid', paid_at = {ts(t0 - off)} WHERE order_id = {oid(num)};")
            if st == "paid" and m == "card":
                w(f"UPDATE orders SET status = 'paid' WHERE id = {oid(num)};")
                w(f"UPDATE order_status_history SET changed_at = {ts(t0 - off)}, changed_by = {uid(c[0])} WHERE order_id = {oid(num)} AND to_status = 'paid';")
            else:
                status_update(num, st, t0 - off, by)
    elif k == "cancel":
        num = e["num"]; o = next(x for x in orders if x["num"] == num); t0 = o["age"]; c = e["cust"]
        w(f"\n-- cancel {num}")
        for sku, qty in e["items"]:
            w(f"INSERT INTO inventory_movements (product_id, movement_type, quantity_change, order_id, note, created_by, created_at) VALUES ({pid(sku)}, 'return', {qty}, {oid(num)}, 'Order cancelled: stock returned', {uid(admin1)}, {ts(e['t'])});")
        paid = o["method"] == "card"
        w(f"UPDATE payments SET status = '{'refunded' if paid else 'failed'}' WHERE order_id = {oid(num)};")
        status_update(num, "cancelled", e["t"], admin1)

w("\n-- ---------- carts left open by two customers")
for email, lines in [("youssef@nexora.test", [("NX-KB-007", 1), ("NX-AC-021", 2)]), ("customer@nexora.test", [("NX-MN-015", 1)])]:
    w(f"INSERT INTO carts (user_id) VALUES ({uid(email)});")
    for sku, qty in lines:
        w(f"INSERT INTO cart_items (cart_id, product_id, quantity) VALUES ((SELECT id FROM carts WHERE user_id = {uid(email)}), {pid(sku)}, {qty});")

w("\n-- ---------- VIP30 was redeemed while active, then paused by an admin")
w("UPDATE promo_codes SET is_active = FALSE WHERE code = 'VIP30';")
w("\nCOMMIT;")
w("\n-- Sanity summary")
w("SELECT (SELECT count(*) FROM products) AS products, (SELECT count(*) FROM orders) AS orders, (SELECT count(*) FROM inventory_movements) AS movements, (SELECT count(*) FROM promo_redemptions) AS redemptions;")
open(os.path.join(ROOT, "database_DML.sql"), "w").write("\n".join(out) + "\n")

# ---------------------------------------------------------------- images
img_dir = os.path.join(ROOT, "website", "public", "products")
os.makedirs(img_dir, exist_ok=True)
for p in prod.values():
    open(os.path.join(img_dir, p["slug"] + ".svg"), "w").write(render(p["art"], p["accent"], p["name"]))
print(f"products={len(prod)} orders={len(orders)} lines={len(out)}")
print("final stock (low items):", {s: FINAL[s] for s in LOW_NO_RECEIPT})
print("promo uses:", dict(used_total))

#!/usr/bin/env python3
"""Builds ../report.pdf. Schema facts are read from the live database; diagrams and screenshots come from ../docs."""
import os, datetime, psycopg2
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether, NextPageTemplate, Preformatted

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = lambda *p: os.path.join(ROOT, *p)
FD = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Body", FD + "DejaVuSans.ttf")); pdfmetrics.registerFont(TTFont("Body-B", FD + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Mono", FD + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-B", italic="Body", boldItalic="Body-B")

NAVY, BLUE, ORANGE, GRAY, LIGHT = colors.HexColor("#0B1120"), colors.HexColor("#2F6FE0"), colors.HexColor("#E8701F"), colors.HexColor("#64748B"), colors.HexColor("#EEF2F8")
S = dict(
    body=ParagraphStyle("body", fontName="Body", fontSize=9.3, leading=13.6, spaceAfter=6),
    small=ParagraphStyle("small", fontName="Body", fontSize=8, leading=11, textColor=GRAY),
    h1=ParagraphStyle("h1", fontName="Body-B", fontSize=18, leading=22, textColor=NAVY, spaceBefore=4, spaceAfter=10),
    h2=ParagraphStyle("h2", fontName="Body-B", fontSize=12, leading=16, textColor=BLUE, spaceBefore=10, spaceAfter=5),
    cell=ParagraphStyle("cell", fontName="Body", fontSize=7.8, leading=10),
    cellb=ParagraphStyle("cellb", fontName="Body-B", fontSize=7.8, leading=10, textColor=colors.white),
    cap=ParagraphStyle("cap", fontName="Body", fontSize=8, leading=10, textColor=GRAY, alignment=TA_CENTER, spaceBefore=3, spaceAfter=10),
    code=ParagraphStyle("code", fontName="Mono", fontSize=7.4, leading=9.6),
    bullet=ParagraphStyle("bullet", fontName="Body", fontSize=9.3, leading=13.2, leftIndent=12, bulletIndent=2, spaceAfter=2),
)
P = lambda t, s="body": Paragraph(t, S[s])
def bullets(items): return [Paragraph(i, S["bullet"], bulletText="•") for i in items]
def tbl(rows, widths, header=True, zebra=True):
    data = [[Paragraph(str(c), S["cellb"] if (header and r == 0) else S["cell"]) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header: st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    if zebra: st += [("BACKGROUND", (0, r), (-1, r), LIGHT) for r in range(2 if header else 1, len(rows), 2)]
    t.setStyle(TableStyle(st)); return t

def img(path, max_w, max_h, crop_h=None, caption=None):
    im = PILImage.open(path); w, h = im.size
    if crop_h and h > crop_h * w:
        cropped = path.replace(".png", "_crop.png").replace("/docs/", "/docs/.tmp_")
        os.makedirs(os.path.dirname(cropped), exist_ok=True); im.crop((0, 0, w, int(crop_h * w))).convert("RGB").save(cropped); path, h = cropped, int(crop_h * w)
    sc = min(max_w / w, max_h / h); flow = [Image(path, width=w * sc, height=h * sc)]
    if caption: flow.append(Paragraph(caption, S["cap"]))
    return KeepTogether(flow)

# ---------------- facts from the live database
c = psycopg2.connect(os.environ.get("DATABASE_URL", "postgresql://nexora:nexora_dev_pw@localhost:5432/nexora")); cur = c.cursor()
cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'"); n_tables = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' AND contype='f'"); n_fk = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' AND contype='c'"); n_chk = cur.fetchone()[0]
cur.execute("SELECT count(DISTINCT trigger_name) FROM information_schema.triggers WHERE trigger_schema='public'"); n_trg = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='public'"); n_idx = cur.fetchone()[0]
cur.execute("SELECT (SELECT count(*) FROM products),(SELECT count(*) FROM orders),(SELECT count(*) FROM users),(SELECT count(*) FROM inventory_movements),(SELECT count(*) FROM promo_redemptions),(SELECT count(*) FROM supplier_orders)"); demo = cur.fetchone()
cur.execute("""SELECT c.conrelid::regclass::text, string_agg(DISTINCT a.attname, ', ') FILTER (WHERE true) FROM pg_constraint c JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum = ANY(c.conkey) WHERE c.contype='p' AND c.connamespace='public'::regnamespace GROUP BY 1""")
pks = dict(cur.fetchall())
cur.execute("""SELECT c.conrelid::regclass::text, string_agg(DISTINCT a.attname || ' → ' || c.confrelid::regclass::text, '; ') FROM pg_constraint c JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum = ANY(c.conkey) WHERE c.contype='f' AND c.connamespace='public'::regnamespace GROUP BY 1""")
fks = dict(cur.fetchall())
cur.execute("SELECT table_name, count(*) FROM information_schema.columns WHERE table_schema='public' GROUP BY 1"); ncols = dict(cur.fetchall())
PURPOSE = {"users": "Accounts (customer/admin)", "sessions": "Login sessions (hashed token)", "categories": "Product categories", "products": "Catalogue items", "product_images": "Product pictures", "inventory": "Current stock + reorder rules", "inventory_movements": "Append-only stock ledger", "suppliers": "Suppliers", "product_suppliers": "Product ↔ supplier with cost (M:N)", "supplier_orders": "Purchase orders", "supplier_order_items": "Purchase-order lines", "carts": "One cart per customer", "cart_items": "Cart lines", "orders": "Customer orders (with shipping snapshot)", "order_items": "Order lines (price/name snapshot)", "payments": "Payment attempts", "promo_codes": "Discount codes and limits", "promo_redemptions": "Each use of a code", "order_status_history": "Status audit trail", "newsletter_subscribers": "Newsletter opt-ins"}

# ---------------- document
def footer(canv, doc):
    canv.saveState(); canv.setFont("Body", 7.5); canv.setFillColor(GRAY)
    w, h = doc.pagesize; canv.drawString(2 * cm, 1.1 * cm, "NEXORA — E-Commerce Order Processing & Inventory Management"); canv.drawRightString(w - 2 * cm, 1.1 * cm, f"Page {doc.page}"); canv.restoreState()
doc = BaseDocTemplate(D("report.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm, title="NEXORA — Project Report", author="Project group")
pf = Frame(2 * cm, 1.8 * cm, A4[0] - 4 * cm, A4[1] - 3.6 * cm, id="p"); lf = Frame(1.5 * cm, 1.6 * cm, landscape(A4)[0] - 3 * cm, landscape(A4)[1] - 3.2 * cm, id="l")
doc.addPageTemplates([PageTemplate("portrait", [pf], onPage=footer, pagesize=A4), PageTemplate("landscape", [lf], onPage=footer, pagesize=landscape(A4))])
W = A4[0] - 4 * cm
E = []
SHOT = lambda n: D("docs", "screenshots", n + ".png")

# cover
E += [Spacer(1, 5 * cm), Paragraph("NEXORA", ParagraphStyle("t", fontName="Body-B", fontSize=44, leading=50, textColor=NAVY)),
      Paragraph("E-Commerce Order Processing &amp; Inventory Management System", ParagraphStyle("t2", fontName="Body", fontSize=15, leading=20, textColor=BLUE, spaceAfter=24)),
      Paragraph("Project report: features, ERD, relational schema, normalization, constraints, transactions, every screen, testing", S["body"]), Spacer(1, 1.2 * cm),
      tbl([["Course", "Introduction to Database Systems — Project, Fall 2026"], ["Members", "Ahmed Ashraf (2204003)<br/>Mahmoud Ibrahim (2204208)"], ["Date", datetime.date.today().strftime("%d %B %Y")], ["Stack", "Next.js 15 · TypeScript · PostgreSQL 16 · Tailwind CSS"]], [3.2 * cm, W - 3.2 * cm], header=False, zebra=False),
      Spacer(1, 1.5 * cm), P("Payments in the demo are simulated. All figures in this report were produced from the running system; the testing chapter states exactly what was and was not executed.", "small"), PageBreak()]

# contents
E += [P("Contents", "h1")] + bullets(["1. Introduction", "2. Business requirements and feature coverage", "3. System overview", "4. Entity-relationship diagram", "5. Relational schema", "6. Normalization (1NF, 2NF, 3NF)", "7. Constraints and triggers", "8. Transactions and concurrency", "9. Screens", "10. Testing", "11. Team contributions", "12. Known limitations and honest notes"]) + [PageBreak()]

# 1 intro
E += [P("1. Introduction", "h1"),
      P("NEXORA is a premium technology store (keyboards, monitors, headphones, smart devices, workspace gear and networking). The system has two kinds of users: <b>customers</b>, who browse, buy and track orders, and <b>administrators</b>, who run the store: catalogue, stock, suppliers, promotions and reports."),
      P(f"The central design goal was a database that keeps the business correct on its own. The schema has <b>{n_tables} tables</b>, <b>{n_fk} foreign keys</b>, <b>{n_chk} CHECK constraints</b>, <b>{n_trg} triggers</b> and <b>{n_idx} indexes</b>; the checkout, stock, promo and supplier-receiving operations are transactional, and the website only adds friendlier validation and presentation on top."),
      P(f"Demo data loaded by <font name='Mono'>database_DML.sql</font>: {demo[0]} products, {demo[2]} users, {demo[1]} historical orders, {demo[5]} supplier orders, {demo[4]} promo redemptions and {demo[3]} stock-ledger entries, all passing through the real constraints and triggers.")]

# 2 requirements
E += [P("2. Business requirements and feature coverage", "h1"), P("Every requirement in the brief maps to implemented, working functionality:")]
E += [tbl([["Req.", "Requirement", "Where it is implemented"],
    ["A1", "Add/update products", "Admin → Products (create, edit, archive, image upload, categories)"],
    ["A2", "Track stock; reorder when low", "Admin → Inventory: levels, thresholds, valuation, ledger, “Reorder low stock” pre-fills a purchase order"],
    ["A3", "Confirm supplier order on arrival → stock updates", "Admin → Purchase orders: draft → sent → received; one transaction; cannot be received twice"],
    ["A4", "Promo codes", "Admin → Promo codes: %/fixed, window, limits, minimum, per-customer limit, redemption history"],
    ["A5", "Reports", "Admin → Reports: sales, top customers, best sellers, pending supplier orders, promo usage, inventory"],
    ["C1", "Sign up, log in/out, update info", "Register, login, logout, profile and password change"],
    ["C2", "Search and browse with availability", "Catalogue: search, category/price filters, sort, pagination, stock badges (admins can browse too)"],
    ["C3", "Cart", "Add/remove/change quantity, availability warnings, persisted in the database"],
    ["C4", "Checkout, pay, promo code", "4-step checkout; server-calculated totals; simulated card/COD/bank transfer"],
    ["C5", "Past orders", "Order history, details, line items and status timeline; cancel before shipping"],
    ["D1", "3NF", "Section 6"], ["D2", "Constraints and triggers", "Section 7"], ["D3", "Transactions", "Section 8"]], [1.2 * cm, 5.3 * cm, W - 6.5 * cm])]
E += [P("The 12 edge cases from the specification are each covered by an executed test: buying more than available, two customers racing for the last item, expired promo, exhausted promo, empty cart, manipulated price, receiving a supplier order twice, a checkout failing half-way, accessing another customer’s order, deleting a product with history, stock vanishing mid-checkout and invalid supplier quantities.", "small"), PageBreak()]

# 3 overview
E += [P("3. System overview", "h1"),
      tbl([["Layer", "Technology and responsibility"],
        ["Browser UI", "Next.js 15 (App Router, React 19, TypeScript), Tailwind CSS 4 with the NEXORA palette (navy #0B1120, charcoal #151B2B, electric blue #4D8DFF, warm orange #FF8A3D), hand-written shadcn-style components, React Hook Form + Zod validation, Recharts, Lucide icons. Fonts are self-hosted (Sora, Instrument Sans)."],
        ["API", "REST-style route handlers under /api. Each request is validated with Zod, authenticated through a server-side session, authorized by role and by ownership, then handed to business-logic services."],
        ["Services", "Server-only modules (catalog, cart, checkout, orders, promo, admin) that run SQL with explicit transactions and row locks."],
        ["Database", "PostgreSQL 16: constraints, triggers and views enforce integrity regardless of which client writes."]], [3 * cm, W - 3 * cm]),
      Spacer(1, 6), P("<b>Validation at three levels.</b> Browser: required fields, formats, numeric ranges, friendly messages and loading/success states. Server: every request is parsed with Zod; totals, prices, stock and promo eligibility are recomputed from the database; permissions and order ownership are checked. Database: NOT NULL, UNIQUE, CHECK, FK and triggers make invalid states unrepresentable."),
      P("<b>Security.</b> bcrypt hashes; random session tokens stored only as SHA-256 hashes in an httpOnly, SameSite=Lax cookie; role-based authorization on every admin API and page; parameterised SQL only; same-origin check on state-changing requests; uploads validated by file signature; no hashes or secrets in API responses; security headers."),
      P("<b>Design.</b> Dark, minimal interface in the brand palette with restrained motion, consistent controls and focus states, semantic markup, skip link, labelled forms and responsive layouts from phone to desktop."), PageBreak()]

# 4 ERD
E += [P("4. Entity-relationship diagram", "h1"), P("The diagram below is generated from the live PostgreSQL catalog (<font name='Mono'>tools/gen_erd.py</font>), so every relationship and cardinality matches the implemented database. Mermaid source: <font name='Mono'>docs/erd.mmd</font>. Crow’s-foot notation: a bar/circle marks mandatory/optional on each end.")]
LW, LH = landscape(A4)
E += [NextPageTemplate("landscape"), PageBreak(), img(D("docs", "erd.png"), LW - 3 * cm, LH - 4.4 * cm, caption="Figure 1 — Complete ERD (20 entities). Open docs/erd.png for full resolution."), PageBreak(),
      P("4.1 Ordering domain", "h2"), img(D("docs", "erd-ordering.png"), LW - 3 * cm, LH - 5.6 * cm, caption="Figure 2 — Accounts, carts, orders, payments, promo codes and status history"), PageBreak(),
      P("4.2 Catalogue, inventory and supply domain", "h2"), img(D("docs", "erd-supply.png"), LW - 3 * cm, LH - 5.6 * cm, caption="Figure 3 — Catalogue, stock ledger, suppliers and purchase orders (orders shown for the sale link)"),
      NextPageTemplate("portrait"), PageBreak()]
E += [P("4.3 Relationships and cardinalities", "h2"), tbl([["Relationship", "Cardinality", "Implemented by"],
    ["User → Order", "1 : N", "orders.user_id (RESTRICT)"], ["User → Cart", "1 : 0..1", "carts.user_id UNIQUE"], ["Cart ↔ Product", "M : N", "cart_items (PK cart_id, product_id)"],
    ["Order ↔ Product", "M : N", "order_items, UNIQUE (order_id, product_id)"], ["Order → Payment", "1 : N", "payments.order_id"], ["Order → Promo redemption", "1 : 0..1", "promo_redemptions.order_id UNIQUE"],
    ["Promo code → Redemption", "1 : N", "promo_redemptions.promo_code_id"], ["Category → Product", "1 : N", "products.category_id (RESTRICT)"], ["Product → Inventory", "1 : 1", "inventory.product_id = PK and FK"],
    ["Product → Stock movement", "1 : N", "inventory_movements.product_id"], ["Product ↔ Supplier", "M : N", "product_suppliers (unit_cost per pair)"], ["Supplier → Purchase order → Items → Product", "1 : N → M : N", "supplier_orders, supplier_order_items"]], [5.5 * cm, 2.5 * cm, W - 8 * cm]), PageBreak()]

# 5 schema
E += [P("5. Relational schema", "h1"), P("Primary keys are surrogate identity columns except for the pure junction tables (<font name='Mono'>cart_items</font>, <font name='Mono'>product_suppliers</font>) whose natural composite key is used, and <font name='Mono'>inventory</font>, whose key is its parent’s key (1:1). Natural/business keys (email, SKU, slug, order number, promo code) are UNIQUE. The full column-level reference with types, defaults, CHECK constraints, triggers and indexes is in <font name='Mono'>docs/schema-reference.md</font>.")]
rows = [["Table", "Cols", "Purpose", "Primary key", "Foreign keys"]]
for t in sorted(PURPOSE): rows.append([f"<font name='Mono'>{t}</font>", ncols.get(t, ""), PURPOSE[t], pks.get(t, ""), fks.get(t, "—")])
E += [tbl(rows, [3.7 * cm, 0.9 * cm, 3.9 * cm, 2.6 * cm, W - 11.1 * cm]),
      P("Enumerated types restrict state fields to valid values: user_role, order_status, payment_status, payment_method, supplier_order_status, discount_type, movement_type. Views (<font name='Mono'>v_order_item_totals</font>, <font name='Mono'>v_supplier_order_totals</font>, <font name='Mono'>v_inventory_status</font>) expose derived values without storing them.", "small"), PageBreak()]

# 6 normalization
E += [P("6. Normalization", "h1"),
      P("<b>First normal form.</b> All columns are atomic and every table has a primary key. Repeating groups (the lines of an order, cart or purchase order) are separate child tables. <font name='Mono'>products.specs</font> is a display-only JSONB description; no rule depends on its contents."),
      P("<b>Second normal form.</b> Only composite-key tables can have partial dependencies. In <font name='Mono'>cart_items(cart_id, product_id)</font> the quantity describes the pair; in <font name='Mono'>product_suppliers(product_id, supplier_id)</font> the unit cost depends on the pair (a supplier charges different prices for different products), not on either part alone. Order and purchase-order lines have a surrogate key with a UNIQUE (parent, product) pair and depend on that pair."),
      P("<b>Third normal form.</b> No non-key attribute depends on another non-key attribute. Key functional dependencies:"),
      tbl([["Relation", "Functional dependencies"],
        ["users", "id → email, password_hash, full_name, phone, role, is_active;  email → id"],
        ["products", "id → sku, slug, name, description, category_id, price, unit_cost, …;  sku → id;  slug → id;  category attributes live in categories (category_id → name, slug)"],
        ["orders", "id → order_number, user_id, status, subtotal, discount, shipping, total, promo_code_id, ship_*;  order_number → id; customer attributes are not copied (user_id → users.*)"],
        ["supplier_orders", "id → supplier_id, status, dates;  supplier attributes live in suppliers; total cost is NOT stored (derived by view)"],
        ["inventory", "product_id → quantity_on_hand, reorder_threshold, reorder_quantity"],
        ["promo_codes", "id → all attributes;  code → id"],
        ["product_suppliers", "(product_id, supplier_id) → unit_cost, is_preferred"]], [3.4 * cm, W - 3.4 * cm]),
      P("6.1 Deliberate, documented denormalization", "h2"),
      tbl([["Where", "Why it is necessary"],
        ["order_items.product_name, product_sku, unit_price", "Historical facts: the price paid must not change when the catalogue changes. Immutable by trigger."],
        ["orders.subtotal, discount_amount, shipping_fee, total, ship_*", "Snapshot of the order at placement. CHECK total = subtotal − discount + shipping; amounts frozen by trigger; tests assert subtotal = Σ lines."],
        ["inventory.quantity_on_hand (= Σ ledger)", "O(1), lockable stock reads. Maintained by trigger from the immutable ledger; tests assert equality."],
        ["products.unit_cost", "Last known cost for inventory valuation; refreshed on purchase-order receipt."]], [5.8 * cm, W - 5.8 * cm]), PageBreak()]

# 7 constraints
E += [P("7. Constraints and triggers", "h1"), P(f"The database enforces its own rules ({n_chk} CHECK constraints, {n_fk} foreign keys, UNIQUE and partial-unique indexes, {n_trg} triggers). The web application adds validation for good error messages, but no rule depends on it."),
      tbl([["Category", "Examples"],
        ["Value rules", "price ≥ 0; unit_cost ≥ 0; stock ≥ 0; reorder threshold ≥ 0; cart quantity 1..99; supplier item quantity > 0; ledger change ≠ 0; discount percentage ≤ 100; expires_at > starts_at; discount_amount ≤ subtotal; total = subtotal − discount + shipping"],
        ["Uniqueness", "email (case-insensitive), SKU, slug, promo code, order number, transaction reference, session token hash, one cart per customer, one redemption per order, one primary image and one preferred supplier per product"],
        ["Consistency", "received ⇔ received_at set; paid/refunded ⇔ paid_at set; a sale movement must be negative; adjustments need a note; card_last4 only for card payments; a promo with a discount must be linked"],
        ["Referential actions", "RESTRICT for history-bearing parents (users, products, orders, promo codes, suppliers); CASCADE for pure children (cart items, sessions, images); SET NULL for audit user references"]], [3.4 * cm, W - 3.4 * cm]),
      P("7.1 Triggers and why each exists", "h2"),
      tbl([["Trigger", "Purpose"],
        ["trg_movement_apply", "Applies each ledger entry to inventory with a row lock; the CHECK rejects overselling even if application code is wrong"],
        ["trg_inventory_guard", "Stock cannot be edited directly, only through the ledger"],
        ["trg_movements_immutable", "The ledger is an audit log: no UPDATE/DELETE"],
        ["trg_product_inventory", "Every product gets its inventory row"],
        ["trg_orders_status_guard / trg_orders_initial_status", "Order state machine, automatic status history, frozen amounts/owner/promo"],
        ["trg_payments_status_guard", "pending → paid/failed, paid → refunded only"],
        ["trg_redemption_enforce", "Locks the promo row; re-checks activity, window, minimum, total and per-customer limits"],
        ["trg_supplier_order_guard / trg_supplier_items_guard", "draft → ordered → received state machine (a delivery cannot be received twice); items frozen after sending"],
        ["trg_*_no_delete, trg_order_items_no_update", "Orders, lines, payments and redemptions are never deleted; lines never rewritten"],
        ["trg_carts_customer_only / trg_orders_customer_only", "Admin accounts cannot own carts or orders"],
        ["trg_*_updated (6)", "Maintain updated_at"]], [5.2 * cm, W - 5.2 * cm]), PageBreak()]

# 8 transactions
E += [P("8. Transactions and concurrency", "h1"), P("Multi-step operations run in a single transaction at READ COMMITTED with explicit, ordered row locks; serialization failures and deadlocks are retried. Constraints back every invariant, so a locking mistake cannot corrupt data."),
      tbl([["Operation", "Steps (all or nothing)", "Protection"],
        ["Checkout", "lock cart row → lock inventory rows in id order → re-read prices/stock → validate promo (row lock) → insert order, lines (snapshots), stock movements, redemption, payment → clear cart", "Insufficient stock, declined payment, promo failure or any error rolls everything back. Double submit yields one order."],
        ["Receive supplier order", "lock order → require status ordered → add every line to stock via ledger → update unit costs → mark received", "Second/simultaneous receive refused; stock added once"],
        ["Cancel order", "lock order → return each line to stock → refund paid payment → set cancelled", "Restocks once; illegal states refused by trigger"],
        ["Inventory adjustment", "lock inventory row → ledger entry with reason", "Cannot go below zero"]], [3 * cm, W - 8.2 * cm, 5.2 * cm]),
      P("Proof from the executed test suite: two customers racing for the last unit → exactly one succeeds; 20 concurrent buyers for 5 units → exactly 5 orders and stock 0; 8 concurrent checkouts with a 3-use promo → exactly 3 redemptions; two admins receiving the same delivery → stock added once; a forced failure after stock deduction leaves no order, no movement, intact cart.", "small"), PageBreak()]

# 9 screens
E += [P("9. Screens", "h1"), P("Screenshots were captured from the running application against the demo data (WebKit rendering engine). Tall pages are cropped to fit.")]
cust = [("01-home", "Home page: hero with a live featured product, categories, featured / new / best sellers, offers from the database, newsletter"), ("02-catalog", "Product catalogue with filters, sorting and pagination"), ("03-catalog-filtered", "Filtered catalogue (monitors, in stock, price descending)"),
        ("04-product", "Product details: price, availability, quantity selector, specifications, related products"), ("05-login", "Sign in"), ("06-register", "Registration with validation hints"),
        ("07-cart", "Shopping cart"), ("08-checkout", "Checkout, step 1 of 4 with live server-side order summary"), ("09-account", "Profile and password management"), ("10-orders", "Order history"), ("11-order-detail", "Order details, status timeline, shipping and payment")]
adm = [("20-admin-dashboard", "Dashboard: live KPIs, revenue chart, recent orders, low stock, best sellers"), ("21-admin-orders", "Orders with filters"), ("22-admin-order-detail", "Order detail with next-step actions"), ("23-admin-products", "Product management"),
       ("24-admin-product-edit", "Edit product with image upload and stock history"), ("25-admin-categories", "Categories"), ("26-admin-inventory", "Inventory: levels, thresholds, valuation, low-stock flags"), ("27-admin-movements", "Stock ledger"),
       ("28-admin-suppliers", "Suppliers"), ("29-admin-supplier-detail", "Supplier detail"), ("30-admin-purchase-orders", "Purchase orders"), ("31-admin-purchase-order", "Purchase order with receive action"), ("32-admin-new-po", "New purchase order pre-filled from low-stock suggestions"),
       ("33-admin-promos", "Promo codes with state and usage"), ("34-admin-redemptions", "Promo redemption history"), ("35-admin-customers", "Customers"), ("36-admin-reports", "Reports")]
E += [P("9.1 Customer website", "h2")]
for i, (n, cap) in enumerate(cust): E.append(img(SHOT(n), W * 0.92, 10.2 * cm, crop_h=1.05, caption=f"Figure {4+i} — {cap}"))
E += [PageBreak(), P("9.2 Administration console", "h2")]
for i, (n, cap) in enumerate(adm): E.append(img(SHOT(n), W * 0.92, 10.2 * cm, crop_h=1.0, caption=f"Figure {15+i} — {cap}"))
mob = [SHOT("40-mobile-home"), SHOT("41-mobile-catalog"), SHOT("42-mobile-product")]
ims = []
for m in mob:
    im = PILImage.open(m).convert("RGB"); im = im.crop((0, 0, im.width, min(im.height, 1250))); p2 = m.replace("/docs/", "/docs/.tmp_m_"); os.makedirs(os.path.dirname(p2), exist_ok=True); im.save(p2); ims.append(Image(p2, width=5.1 * cm, height=5.1 * cm * im.height / im.width))
E += [PageBreak(), P("9.3 Mobile layout (390 px wide)", "h2"), Table([ims], colWidths=[5.6 * cm] * 3), P("Figure 32 — Home, catalogue and product page on a phone-sized viewport (top of page)", "cap"), PageBreak()]

# 10 testing
E += [P("10. Testing", "h1"), P("All figures come from actual executions on PostgreSQL 16 with a production build."),
      tbl([["Suite", "Tests", "Result"], ["Unit (validation schemas, discount maths, shipping, payment simulator)", "39", "39 passed"], ["Integration on a real PostgreSQL test database (constraints, triggers, checkout, concurrency, promo, supplier receiving, inventory, auth)", "80", "80 passed"],
        ["End-to-end over HTTP with Playwright (customer and admin workflows, authorization, validation, injection)", "18", "18 passed"], ["End-to-end in a browser (Playwright + Chromium)", "3", "written, <b>not executed</b>"]], [W - 5 * cm, 1.6 * cm, 3.4 * cm]),
      P("<b>Why the browser tests were not executed:</b> the build environment could not download a Playwright Chromium. The same workflows are covered by the executed HTTP-level suite, and the pages were rendered in a real browser engine for the screenshots above. The browser specs are in the repository and can be run with <font name='Mono'>npx playwright install chromium &amp;&amp; npx playwright test --project=ui</font>."),
      P("10.1 Defects found by testing", "h2")] + bullets(["<b>Double-submitted checkout created two orders</b> and deducted stock twice: the second transaction reused a stale read of the cart after waiting for the lock. Fixed by locking the cart row in its own statement first; regression test added.", "Header navigation wrapped onto two lines at 1280 px (found while reviewing screenshots); fixed.", "A client-only helper was called from server components, returning HTTP 500 on the home page; found by the all-pages smoke test; fixed."]) + [PageBreak()]

# 11 team
E += [P("11. Team contributions", "h1"), P("Every member must be able to explain the design in the discussion."),
      tbl([["Member", "Student ID", "Role", "Contribution"],
           ["Ahmed Ashraf", "2204003", "Database and backend", "ERD, schema, constraints, triggers, API, transactions, business logic"],
           ["Mahmoud Ibrahim", "2204208", "Frontend and QA", "Customer website, admin console, validation, tests, report"]], [3.4 * cm, 2.4 * cm, 4.3 * cm, W - 10.1 * cm]),
      Spacer(1, 1 * cm), P("12. Known limitations and honest notes", "h1")] + bullets([
      "Payments are simulated; no payment provider is integrated. Only the last four card digits are stored.",
      "Product pictures are generated vector illustrations, not photographs.",
      "Prisma was not used: its engine binaries could not be downloaded in the build environment, so the application uses the <font name='Mono'>pg</font> driver with explicit SQL; the hand-written DDL is the migration source of truth.",
      "shadcn/ui components are hand-written in the same style (the shadcn CLI also needs network access).",
      "Docker Compose is provided but was not run in the build environment; the database was verified on a local PostgreSQL 16 with identical credentials.",
      "Browser (Playwright UI) tests were written but not executed (see section 10).",
      "Promo redemptions of cancelled orders still count toward usage limits (documented business decision).",
      "Email delivery (newsletter, order confirmation) is not implemented; subscriptions are stored only."])
doc.build(E)
print("report.pdf built", os.path.getsize(D("report.pdf")) // 1024, "KB")

# Nexora
# NEXORA — E-commerce order processing & inventory management

A premium-technology online store with a separate admin console, built on a normalized PostgreSQL database that enforces its own business rules (constraints, triggers, transactions).

* **Storefront:** home, catalogue (search, category/price filters, sorting, pagination), product pages, accounts, cart, multi-step checkout with promo codes, order history and tracking.
* **Admin:** dashboard with live statistics and charts, products and categories (with image upload), inventory with a stock ledger and low-stock alerts, suppliers, purchase orders with transactional receiving, promo codes with redemption history, orders, customers and reports.
* **Database:** 20 tables, 28 foreign keys, 50 CHECK constraints, 23 triggers, 3 views. 3NF, documented in [`docs/database-design.md`](docs/database-design.md).

> Payments are **simulated**. No payment provider is integrated and no card number is ever stored. Product pictures are generated illustrations, not photographs.

## Requirements
* Node.js 20 or newer (developed on 22) and npm
* PostgreSQL 14+ — either Docker (recommended) or a local server

## Run it, step by step
```bash
# 1. Database (Docker). Creates the `nexora` and `nexora_test` databases.
docker compose up -d
#    ...or use your own PostgreSQL: create a role `nexora` / password `nexora_dev_pw` and databases `nexora` and `nexora_test`.

# 2. Application dependencies and configuration
cd website
cp ../.env.example .env.local
npm install

# 3. Create the schema and load demo data
npm run db:migrate     # applies ../database_DDL.sql
npm run db:seed        # loads  ../database_DML.sql (34 products, 68 orders, 8 suppliers orders…)
#    start over any time with:  npm run db:reset

# 4. Start
npm run dev            # http://localhost:3000     (or: npm run build && npm start)
```
You can also load the SQL files directly: `psql -d nexora -f database_DDL.sql -f database_DML.sql`.

## Demo credentials (development only)
| Role | Email | Password |
|---|---|---|
| Admin | `admin@nexora.test` | `Admin#12345` |
| Admin (inventory) | `inventory@nexora.test` | `Admin#12345` |
| Customer (has past orders) | `customer@nexora.test` | `Customer#12345` |
| Customers | `laila@`, `youssef@` (has a cart), `nour@`, `karim@`, `salma@`, `mariam@`, `ahmed@` `nexora.test` | `Customer#12345` |

**Simulated cards:** `4242 4242 4242 4242` succeeds · `4000 0000 0000 0002` is declined · `4000 0000 0000 9995` fails (insufficient funds). Any future expiry (e.g. `12/35`) and any 3-digit code.

**Promo codes in the demo data:** `WELCOME10` (10%, first order, min $50) · `NEXORA25` ($25 off over $200) · `BLACKFRIDAY` (expired) · `FLASH5` (usage limit reached) · `VIP30` (deactivated) · `SUMMER15` (expired) · `NEWYEAR27` (not started yet).

Things worth trying: buy the last Forge 75 keyboard (only a few left); open Admin → Inventory and use *Reorder low stock*; receive the overdue Pixel Display purchase order and try to receive it twice; cancel an order and watch stock return.

## Tests
```bash
cd website
npm test                           # 119 unit + integration tests on a real PostgreSQL TEST database
npm run build && npx playwright test --project=api    # 18 end-to-end HTTP workflows
npx playwright install chromium && npx playwright test --project=ui   # browser specs (see docs/testing.md)
```
Details and the honest list of what was and was not executed: [`docs/testing.md`](docs/testing.md).

## Project layout
```
project-nexora/
  README.md  report.pdf  database_DDL.sql  database_DML.sql  .env.example  docker-compose.yml
  docs/        erd.mmd (+ png), schema-reference.md, database-design.md, business-rules.md,
               api-documentation.md, testing.md, screenshots/
  website/     Next.js app (src/app pages + API routes, src/server business logic, scripts/ migrate+seed)
    tests/     unit/, integration/, e2e/   (see tests/README.md at the repo root)
  tools/       generate_dml.py (demo data), gen_erd.py (ERD from the live DB), screenshot.py, build_report.py
```

## Technology notes and deviations from the brief
* **Next.js 15 + TypeScript, Tailwind CSS 4, React Hook Form + Zod, Recharts, Framer Motion available, Lucide icons**, PostgreSQL, `bcryptjs` for password hashing, session cookies stored server-side.
* **No Prisma.** Prisma's CLI must download engine binaries at install time and that was not possible in the build environment, so data access uses `pg` with explicit SQL. The hand-written `database_DDL.sql` is the source of truth for migrations (a runner applies it), which also keeps every constraint and trigger visible.
* **shadcn/ui components are hand-written** in the same style (Radix primitives + class-variance-authority) because the shadcn CLI also needs network access. Framer Motion is installed but animations are intentionally minimal (CSS transitions only).
* Docker Compose is provided but was **not executed** in the build environment (no Docker daemon there); the database was verified on a local PostgreSQL 16 using the same credentials.
* Browser (Playwright `ui`) tests are included but were not executed here; see `docs/testing.md`.

## Security summary
bcrypt password hashes; httpOnly SameSite=Lax session cookie (set `COOKIE_SECURE=true` behind HTTPS); server-side authorization on every API and admin page; parameterised SQL everywhere; Zod validation on every request; same-origin check on writes; image uploads validated by file signature (SVG rejected); no sensitive fields in API responses; security headers (`X-Frame-Options`, `nosniff`, referrer policy).

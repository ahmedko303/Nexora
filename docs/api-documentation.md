# NEXORA — REST API

Base URL `http://localhost:3000`. JSON in, JSON out. Authentication is a session cookie (`nexora_session`, httpOnly) set by login/register. Mutating requests with a cross-origin `Origin` header are rejected (403).

**Errors** always have the shape `{ "error": "human readable", "code": "machine_code", "fields"?: { "field": "message" } }`.

| Status | Meaning |
|---|---|
| 400 | Malformed JSON, invalid id, business precondition (e.g. empty cart) |
| 401 | Not signed in |
| 402 | Simulated payment declined |
| 403 | Signed in but not allowed (admin only, or cross-origin) |
| 404 | Not found (also used for other customers' orders) |
| 409 | Conflict: duplicate, insufficient stock, illegal state transition, already received |
| 422 | Validation failed (`fields` lists messages) or promo not applicable (`code` = `promo_*`) |

Roles: **public**, **customer** (customers only; admins get 403), **admin**.

## Authentication & profile
| Method | Path | Role | Body / notes |
|---|---|---|---|
| POST | `/api/auth/register` | public | `{ fullName, email, password, phone? }` → creates a customer and signs in |
| POST | `/api/auth/login` | public | `{ email, password }` → `{ user: { id, email, fullName, role } }` |
| POST | `/api/auth/logout` | any | Destroys the session |
| GET | `/api/me` | signed in | Current user (never includes the password hash) |
| PATCH | `/api/me` | signed in | `{ fullName, phone? }` |
| POST | `/api/me/password` | signed in | `{ currentPassword, newPassword }` |

## Catalogue
| Method | Path | Role | Notes |
|---|---|---|---|
| GET | `/api/products` | public | Query: `q`, `category` (slug), `minPrice`, `maxPrice`, `inStock=1`, `sort=popular\|price_asc\|price_desc\|newest`, `page`, `pageSize` (≤48) → `{ items, total, page, pages }` |
| GET | `/api/products/{slug}` | public | Detail with images, specs, stock |
| POST | `/api/newsletter` | public | `{ email }` |

## Cart, checkout, orders (customer)
| Method | Path | Notes |
|---|---|---|
| GET | `/api/cart` | Lines, availability problems, subtotal |
| POST | `/api/cart/items` | `{ productId, quantity }` — merges; 409 if above stock |
| PATCH | `/api/cart/items/{productId}` | `{ quantity }` |
| DELETE | `/api/cart/items/{productId}` | |
| POST | `/api/checkout/quote` | `{ promoCode? }` → `{ subtotal, discount, shipping, total, promo, promoError }` (read-only preview) |
| POST | `/api/checkout` | `{ shipping, payment, promoCode? }` → `{ orderId, orderNumber, total, status, paymentStatus }`. Any price fields are ignored. |
| GET | `/api/orders` | The caller's orders |
| GET | `/api/orders/{id}` | Detail: lines, payment, status history (404 if not yours) |
| POST | `/api/orders/{id}/cancel` | Allowed while `pending`/`paid` |

`shipping`: `{ recipient, phone, addressLine, city, region?, postalCode?, country }`.
`payment`: `{ method: "card", cardNumber, cardExpiry: "MM/YY", cardCvc }` or `{ method: "cash_on_delivery" }` or `{ method: "bank_transfer" }`.

## Admin
| Method | Path | Notes |
|---|---|---|
| GET | `/api/admin/dashboard` | KPIs, 30-day sales series, recent orders, low stock, best sellers |
| GET | `/api/admin/reports?from=&to=` | Sales, top customers, best sellers, pending supplier orders, promo usage, inventory valuation |
| GET/POST | `/api/admin/products` | List (`q`, `categoryId`, `status`, `page`) / create |
| GET/PUT/PATCH/DELETE | `/api/admin/products/{id}` | PATCH `{ isActive }` archives/restores; DELETE only when no history (else 409 `has_history`) |
| POST | `/api/admin/uploads` | multipart `file` (PNG/JPEG/WebP ≤ 2 MB, validated by signature) → `{ url }` |
| GET | `/api/uploads/{name}` | Serves uploaded images |
| GET/POST, PUT | `/api/admin/categories`, `/{id}` | |
| GET | `/api/admin/inventory` | Stock, thresholds, valuation (`q`, `filter=low\|out`) |
| POST | `/api/admin/inventory/adjust` | `{ productId, quantityChange, note }` |
| PUT | `/api/admin/inventory/{productId}/thresholds` | `{ reorderThreshold, reorderQuantity }` |
| GET | `/api/admin/inventory/movements?productId=` | Ledger |
| GET/POST, GET/PUT | `/api/admin/suppliers`, `/{id}` | Detail includes products and purchase orders |
| POST | `/api/admin/suppliers/{id}/products` | Link a product: `{ productId, unitCost, isPreferred }` |
| GET/POST | `/api/admin/supplier-orders` | `?status=`, `?suggestions=1`; create `{ supplierId, expectedAt?, notes?, items[] }` |
| GET | `/api/admin/supplier-orders/{id}` | |
| POST | `/api/admin/supplier-orders/{id}/send \| receive \| cancel` | `receive` is idempotent-safe: second call → 409 `already_received` |
| GET/POST, PUT, PATCH | `/api/admin/promos`, `/{id}` | `?redemptions=1` history; PATCH `{ isActive }` |
| GET | `/api/admin/orders`, `/{id}` | `status`, `q`, `page` |
| PATCH | `/api/admin/orders/{id}` | `{ status }` — validated against the state machine |
| GET | `/api/admin/customers` | |

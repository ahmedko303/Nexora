# NEXORA — Business rules

Each rule names where it is enforced: **UI** (form validation), **API** (server-side code), **DB** (constraint/trigger). Critical rules are enforced in at least API and DB.

## Accounts and access
1. Email is unique regardless of case. *(API, DB: `users_email_lower_uq`)*
2. Passwords: 8–72 characters with upper-case, lower-case and a digit; stored only as a bcrypt hash (cost 12). *(UI, API)*
3. Sessions are random 256-bit tokens in an `httpOnly`, `SameSite=Lax` cookie; the database stores only a hash; sessions expire after 14 days and are deleted on logout. *(API, DB)*
4. Customers can only see and change their own cart, profile and orders; another customer's order behaves as "not found". *(API)*
5. Admin routes and APIs require the `admin` role; admin accounts cannot own carts or orders. *(API, DB trigger)*
6. State-changing requests from a foreign `Origin` are rejected (CSRF defence in depth). *(API)*

## Catalogue and stock
7. Prices and costs are never negative; SKU and slug are unique. *(UI, API, DB)*
8. A product is **archived**, not deleted, once it appears in an order, purchase order or stock movement. Archiving removes it from the store and from carts. *(API, DB FK RESTRICT)*
9. Stock changes only through the ledger (`inventory_movements`) with a reason type; the ledger cannot be edited or deleted; stock can never be negative. *(DB)*
10. A product is **low stock** when `quantity_on_hand ≤ reorder_threshold`; **out of stock** at 0. *(DB view)*
11. Manual adjustments need a non-empty reason and may not reduce stock below zero. *(UI, API, DB)*

## Cart and checkout
12. Cart quantity is a whole number from 1 to 99 and cannot exceed available stock (including what is already in the cart). *(UI, API, DB CHECK for 1..99)*
13. Prices, discounts, shipping and totals are always recalculated on the server from the database; client-supplied amounts are ignored. *(API)*
14. Shipping is $9.99 for a subtotal under $150 and free from $150 (measured before discount). *(API)*
15. Checkout is atomic: order, lines (price/name snapshot), stock deduction, promo redemption, payment and cart clearing all succeed or none do. *(API transaction, DB)*
16. If stock is insufficient at checkout (e.g. someone else bought the last unit), the order is refused with a clear message and nothing changes. *(API, DB)*
17. Payments are **simulated**. Cards must pass the Luhn check and not be expired; the test number ending `0002` is declined and `9995` fails for insufficient funds. Card numbers are never stored, only the last four digits. Card payments are `paid` immediately; cash-on-delivery orders go straight to `processing` with a `pending` payment that settles on delivery; bank transfers wait as `pending` until an admin marks them paid.
18. A declined payment aborts the whole checkout (no partial order). *(API transaction)*
19. Double-submitting checkout creates one order. *(API lock on the cart)*

## Promo codes
20. A code is valid when it is active, inside its start/expiry window, the subtotal meets the minimum, the total-use limit is not reached and the customer's own limit is not reached. *(API for messages, DB trigger as the final guard)*
21. Percentage discounts are 0–100%, optionally capped by `max_discount_amount`; fixed discounts never exceed the subtotal; a discount must be at least one cent. *(API, DB CHECKs)*
22. One code per order; the redemption is recorded with the order. A failed checkout consumes no redemption. Redemptions are kept (and still count toward limits) if the order is later cancelled. *(DB)*
23. Concurrent checkouts cannot exceed a usage limit (the promo row is locked). *(API, DB trigger)*

## Orders
24. Status flow: `pending → paid | processing | cancelled`, `paid → processing | cancelled`, `processing → shipped | cancelled`, `shipped → delivered`; `delivered` and `cancelled` are final. Every change is logged with time and actor. *(DB trigger)*
25. Amounts, owner and promo of a placed order cannot change; lines are immutable; orders, lines, payments and redemptions can never be deleted. *(DB triggers)*
26. Customers may cancel their own order while it is `pending` or `paid`; admins until it ships. Cancelling returns every unit to stock and refunds a paid payment, once. *(API transaction)*
27. Admin marking a bank transfer as received sets the order `paid` and settles the payment; delivering a cash-on-delivery order settles its payment. *(API)*

## Suppliers and purchase orders
28. Purchase order lifecycle: `draft → ordered → received`; `cancelled` from draft/ordered. Items can change only in draft. Quantities are positive whole numbers; a product appears once per order. *(API, DB)*
29. Receiving a delivery adds all lines to stock and updates unit costs in one transaction; an order can be received **once** (a second attempt, even simultaneous, is refused and stock is unchanged). *(API lock, DB state machine)*
30. Dashboard and report figures are computed from database records at request time; revenue counts orders that have a paid payment and are not cancelled. *(API)*

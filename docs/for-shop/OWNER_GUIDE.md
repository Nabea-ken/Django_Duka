# Owner guide

For the shop owner (role **admin**). You see the dashboard, Admin, POS, sales, and stock.

## First login

1. Open the shop URL (on the till PC usually `http://127.0.0.1:8000/` or the PC’s LAN IP).
2. Log in with the owner account created at install.
3. You land on **Dashboard**.

Install and backups are in [SETUP_SHOP_OWNER.md](../../SETUP_SHOP_OWNER.md). Training cashiers: [CASHIER_CHEATSHEET.md](CASHIER_CHEATSHEET.md). Stock staff: [STOCK_GUIDE.md](STOCK_GUIDE.md).

## Roles at a glance

| Role | Typical use |
|------|-------------|
| **Admin** (owner) | Dashboard, users, products, prices, VAT, all sales, stock, POS |
| **Cashier** | POS and their own sales history; same-day void / returns on their receipts |
| **Stock manager** | `/stock/` — receive stock, see low stock; not prices or dashboard |

Create users in **Admin → Users**. Set **Role**, keep cashiers **active**, and give the owner **Staff status** so they can open Admin. Role does not turn Superuser status on by itself. The full rules are in [ROLES_AND_PERMISSIONS.md](../for-developers/ROLES_AND_PERMISSIONS.md).

## Shop settings (VAT and receipt)

In **Admin → Shop settings** (one row):

- **Shop name**, **phone**, **address**, and **till number** — printed on receipts  
- **VAT percent** — applied at checkout after discount  
- **Currency label** — usually `KES`  
- **Receipt footer** — short thank-you line  
- **Timezone** — usually `Africa/Nairobi`, so “today” on the dashboard matches the shop  
- **Allow cashier void** — when off, only the owner can void a same-day sale  

Change VAT carefully; it affects every new sale.

## Products and prices

In **Admin**:

1. Add **Categories** (optional but useful).  
2. Add **Products**: barcode (exact digits on the pack), name, buying price, selling price, reorder level, unit.  
3. Add opening stock via **Stock → Receive stock** (or Admin **Stock entries**).  

Tip: click the barcode field and scan with a USB scanner so you don’t mistype EAN codes.  
Disable a product with **Is active** off — history stays; POS won’t sell it.

## Dashboard

`/dashboard/`

- Today’s sales and receipt count  
- Date range: totals, gross profit, top products, by cashier  
- Charts: daily sales and payment methods  
- **Recent sales** in the selected dates (cashier, receipt, total)  
- **Recent stock receipts** in the selected dates (who received stock, product, quantity)  
- **Export CSV** for the selected range  
- Low-stock list (same idea as Stock home)  

Charts count completed sales only. Stock received on `/stock/` shows in Recent stock receipts, not in the sales totals. Voided sales are excluded from completed totals.

## Sales, voids, and returns

- **Sales** (`/sales/`) — all receipts. Open one for detail / print.  
- **Void** — same calendar day only. Cancels the whole sale and puts stock back. Cashiers can void only when **Allow cashier void** is on in Shop settings. The owner can always void a same-day sale.  
- **Partial return** — any later day (while sale is still completed). Choose quantities per line; stock comes back for those units.  

Prefer void for “wrong sale just now”; prefer return for “customer brought items back.”

## Users checklist

After install, confirm you have:

1. Owner: role `admin`, staff, can open `/admin/` and `/dashboard/`  
2. At least one cashier: role `cashier`  
3. Optional stock user: role `stock_manager`  

## End of day

1. Glance at dashboard totals for today.  
2. Confirm low-stock items you’ll reorder.  
3. Backups should already run daily (Task Scheduler + `scripts/backup_postgres.ps1`). If not, ask whoever installed the PC to finish [SETUP §13](../../SETUP_SHOP_OWNER.md).  
4. Prefer not to shut down mid-sale; let Waitress keep running if the till is a dedicated machine.

## Admin vs app pages

| Task | Where |
|------|--------|
| Users, categories, product prices | `/admin/` |
| VAT / shop name | Admin → Shop settings |
| Day’s business view | `/dashboard/` |
| Sell | `/pos/` |
| Receive stock (nicer UI) | `/stock/` |

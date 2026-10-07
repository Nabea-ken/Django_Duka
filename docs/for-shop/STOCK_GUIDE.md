# Stock manager guide

Role: **stock_manager**. Home screen: **Stock** (`/stock/`).

You do **not** need Django Admin for day-to-day receiving. Prices and new products are usually done by the owner in Admin.

## What you can do

| Page | Purpose |
|------|---------|
| `/stock/` | Low-stock alerts + recent receipts |
| `/stock/receive/` | Record goods received |
| `/stock/products/` | Browse products and available qty |

## Receive stock

1. Open **Stock → Receive stock**.  
2. Select the product.  
3. Enter **quantity** received.  
4. Optional: batch reference, expiry date.  
5. **Save receipt**.  

Available stock goes up immediately. Sales later reduce it.

## Low stock

A product is “low” when:

**available ≤ reorder level**

- Reorder level is set on the product by the owner (Admin).  
- Yellow rows on the product list mean low.  
- Owner also sees low stock on the dashboard.

## How available stock is counted (plain language)

- **Plus** quantities from stock receipts (what you receive)  
- **Plus** adjustments (voids / customer returns put stock back)  
- **Minus** quantities sold on receipts  

You don’t edit that math; receiving stock and sales/returns drive it.

## Product list

`/stock/products/`

- Search by name or barcode.  
- See available qty, reorder level, selling price (read-only for you).  
- If a product is missing or the barcode is wrong → ask the owner to fix it in Admin.

## What you should not do

- Change selling/buying prices (owner / Admin)  
- Delete sales or users  
- Rely on Admin stock pages unless the owner trained you on them — prefer `/stock/receive/`

## Daily habit

1. Check **Low stock** on Stock home.  
2. Receive deliveries the same day they arrive.  
3. Tell the owner if barcodes don’t match the packs on the shelf.

# Cashier cheat sheet

Role: **cashier**. Main screen: **POS** (`/pos/`).

## Sell in 6 steps

1. Log in → you should land on POS.  
2. Click the **Barcode** box (keep it focused).  
3. Scan the item (or type barcode + Enter). Or search by name (2+ letters) → **Add Item**.  
4. Adjust **Qty** if needed. Set **Discount** (KES or %) if allowed.  
5. Choose payment:  
   - **Cash** — enter amount paid → **Complete Sale** (change shows automatically).  
   - **Card** — record that they paid by card (no card machine link). Enter amount if prompted.  
   - **M-Pesa** — if STK is on: enter phone (`07…` or `2547…`), customer enters PIN on phone. If STK is off: completes as a labelled M-Pesa sale (cash-style).  
6. Receipt window opens — print if needed. Cart clears for the next customer.

## Scanner tips

- USB scanners type digits then press Enter — same as typing the barcode.  
- If nothing happens: click the barcode box again.  
- “Product not found” → wrong barcode in the system; ask the owner to fix the product.  
- “Insufficient stock” → ask stock/owner to receive stock before selling.

## Low stock warning

Yellow banner means available qty is at or below the product’s reorder level. You can still sell if stock is above zero; tell the owner if it happens often.

## After the sale

- **Sales** menu — your receipts only.  
- Open a receipt → **Print**.  
- **Void sale** (same day only) — cancels the whole receipt and restores stock. Confirm before clicking.  
- **Partial return** — enter return qty per line → **Process return**. Stock comes back for those units.

## Common problems

| Problem | What to do |
|---------|------------|
| Can’t log in | Check username/password with owner |
| Barcode not found | Don’t invent codes — owner must add/fix product |
| M-Pesa waiting forever | Ask customer if PIN was entered; retry or switch to cash if STK failed |
| Page won’t load | Tell owner — server (Waitress) may be stopped |
| Wrong item scanned | Remove line (X) or void the sale if already completed same day |

## Don’t

- Share your password  
- Void old days’ sales (use return instead)  
- Change prices in Admin (cashiers usually have no Admin access)

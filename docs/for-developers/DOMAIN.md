# Domain model

Source of truth: [`backend/duka/models.py`](../../backend/duka/models.py).

## Entity overview

```mermaid
erDiagram
  User ||--o{ Sale : cashiers
  User ||--o{ StockEntry : receives
  Category ||--o{ Product : has
  Product ||--o{ StockEntry : receives
  Product ||--o{ StockAdjustment : adjusts
  Product ||--o{ SaleItem : sold_as
  Sale ||--|{ SaleItem : lines
  Sale ||--o{ SaleReturn : returns
  SaleReturn ||--|{ SaleReturnItem : lines
  SaleItem ||--o{ SaleReturnItem : returned_from
  Sale ||--o| MpesaPayment : paid_by
  ShopSettings ||--|| ShopSettings : singleton_pk1
```

## Models

| Model | Purpose |
|-------|---------|
| `User` | Custom user + `role` |
| `ShopSettings` | Singleton (`pk=1`): shop name, VAT %, currency, receipt footer |
| `Category` | Product grouping |
| `Product` | Barcode (unique), prices, `reorder_level`, `is_active` |
| `StockEntry` | Goods received (positive qty history) |
| `StockAdjustment` | Audited delta (`void` / `return` / `correction`) |
| `Sale` | Receipt header: totals, payment, `status`, optional M-Pesa fields |
| `SaleItem` | Line: qty, `unit_price`, `buying_price` snapshot, subtotal |
| `SaleReturn` / `SaleReturnItem` | Partial returns without deleting sale lines |
| `MpesaPayment` | STK attempt: cart JSON, status, link to `Sale` when paid |

## Stock formula

Available quantity for a product:

```text
available = sum(StockEntry.quantity)
          + sum(StockAdjustment.quantity_delta)
          - sum(SaleItem.quantity)
```

Implemented in `product_available_stock()`.

Implications:

- Selling creates `SaleItem` rows → stock down.  
- **Void** does not delete `SaleItem`; it adds a **positive** `StockAdjustment` (reason `void`) for unrestored qty and sets `Sale.status = voided`.  
- **Return** adds `SaleReturnItem` + positive adjustment (reason `return`).  
- Receiving stock creates `StockEntry` (not an adjustment).  

Low stock when `available <= Product.reorder_level` (active products only).

## Sale money fields

On `Sale`:

- `subtotal_before_tax` — after discount, before VAT  
- `discount_amount`  
- `vat_amount`  
- `total_amount` — what the customer owes  
- `amount_paid`, `change_given`  
- `payment_method`: `cash` | `mpesa` | `card`  
- `status`: `completed` | `voided`  

`SaleItem.buying_price` is snapshotted at checkout for profit reports (dashboard gross profit uses unit − buying × qty).

Totals math: [`services.compute_sale_totals`](../../backend/duka/services.py) — see [POS_AND_PAYMENTS.md](POS_AND_PAYMENTS.md).

## Sale lifecycle

| Action | Rules |
|--------|--------|
| Create | Via `create_sale_from_cart` (cash/card/label M-Pesa or STK callback) |
| Void | Same calendar day, status was `completed`; restores remaining returnable qty via adjustments |
| Partial return | Status `completed`; qty ≤ `sale_item.returnable_quantity` |
| Reports | Prefer `status=completed` only |

`returnable_quantity` = sold qty − sum of return lines for that `SaleItem`.

## Receipt numbers

Format: `RCP-YYYYMMDD-####` (sequence from count of sales created that day + 1). Generated in `next_receipt_number()`.

## ShopSettings

Always use `ShopSettings.get_solo()` — creates `pk=1` if missing. Admin disables add/delete when one exists.

## Roles and groups

| `User.role` | Django group | App access |
|-------------|--------------|------------|
| `admin` | Owner | Dashboard, POS, sales, stock, Admin (if staff) |
| `cashier` | Cashier | POS, own sales |
| `stock_manager` | Stock Manager | `/stock/*` |

Group permission lists live in [`auth.py`](../../backend/duka/auth.py); synced on migrate and user save.

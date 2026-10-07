# POS and payments

Frontend: [`backend/duka/static/duka/pos.js`](../../backend/duka/static/duka/pos.js)  
Checkout core: [`backend/duka/services.py`](../../backend/duka/services.py)  
M-Pesa client: [`backend/duka/mpesa.py`](../../backend/duka/mpesa.py)

## Cart → totals

1. Line subtotal = Σ `(qty × selling_price)`  
2. Discount = fixed KES **or** percent of line subtotal (POS sends one mode)  
3. Taxable = line subtotal − discount (floored at 0)  
4. VAT = taxable × `ShopSettings.vat_percent` / 100  
5. Total = taxable + VAT  

Server always recomputes; never trust client totals alone.

## Barcode / search APIs

| Endpoint | Method | Notes |
|----------|--------|--------|
| `/api/products/lookup/?barcode=` | GET | Exact barcode; includes `available_stock`, `low_stock` |
| `/api/products/search/?q=` | GET | Name/barcode icontains, min length 2 |

Roles: admin, cashier. USB scanners = keyboard wedge into `#barcodeInput` + Enter.

## Cash and card checkout

`POST /api/pos/checkout/`

```json
{
  "items": [{ "product_id": 1, "qty": 2 }],
  "payment_method": "cash",
  "amount_paid": "100.00",
  "discount_amount": "0",
  "discount_percent": null
}
```

- Rejects empty cart, bad qty, missing product, insufficient stock, underpayment (cash/card).  
- Returns `sale` including `receipt_url` (`/sales/<id>/?print=1`).  
- **Card** is a label only (no terminal SDK).

## M-Pesa: two modes

### A) Label mode (STK not configured)

`mpesa_configured()` is false when any required `MPESA_*` setting is empty.

POS still offers M-Pesa; it calls **normal checkout** with `payment_method: "mpesa"` and `amount_paid = total` (no phone STK).

### B) STK mode (Daraja configured)

```mermaid
sequenceDiagram
  participant POS
  participant API
  participant Daraja
  participant Phone
  POS->>API: POST_api_mpesa_initiate
  API->>API: create_MpesaPayment_pending
  API->>Daraja: STK_Push
  Daraja->>Phone: PIN_prompt
  Daraja->>API: POST_api_mpesa_callback
  API->>API: create_Sale_link_payment
  POS->>API: GET_api_mpesa_status
  API-->>POS: success_plus_sale
```

| Endpoint | Role |
|----------|------|
| `POST /api/mpesa/initiate/` | Start STK; body: items, phone, discount fields |
| `GET /api/mpesa/status/<payment_id>/` | Cashier poll (own payments only) |
| `POST /api/mpesa/callback/` | Safaricom; CSRF-exempt; idempotent if sale already linked |

Phone normalization: `07…` / `7…` → `2547…` (`normalize_phone`).

STK amount is sent as **integer shillings** to Daraja. Callback success creates the sale via `create_sale_from_cart` with M-Pesa receipt number stored on `Sale` and `MpesaPayment`.

When STK is configured, `api_pos_checkout` **rejects** `payment_method: mpesa` so sales go through initiate/callback only.

## Env vars (STK)

See [`.env.example`](../../.env.example):

- `MPESA_ENVIRONMENT` — `sandbox` or `production`  
- `MPESA_CONSUMER_KEY` / `SECRET`  
- `MPESA_SHORTCODE` / `PASSKEY`  
- `MPESA_CALLBACK_URL` — public HTTPS (Cloudflare Tunnel + `/api/mpesa/callback/`)  
- `MPESA_TRANSACTION_TYPE` — `CustomerBuyGoodsOnline` (Till) or `CustomerPayBillOnline` (Paybill)  

Shop production installs must use **that shop’s** Daraja app / shortcode. Ops steps: [SETUP_SHOP_OWNER.md §14–15](../../SETUP_SHOP_OWNER.md).

## Receipt print

- Sale detail: thermal-oriented CSS (`~80mm`), `?print=1` auto-triggers `window.print()`.  
- POS opens that URL after successful checkout/STK.

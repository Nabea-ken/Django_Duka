# Architecture

MYDUKA is a **single-shop** Django app: one Postgres database, usually one Windows till PC (Waitress), optional LAN clients, optional Cloudflare Tunnel for M-Pesa callbacks.

## High-level

```mermaid
flowchart TB
  Browser[Browser_POS_Admin]
  Django[Django_duka_app]
  DB[(PostgreSQL)]
  Daraja[Safaricom_Daraja]
  Tunnel[Cloudflare_Tunnel]

  Browser -->|HTTP_LAN_or_localhost| Django
  Django --> DB
  Browser -->|STK_poll| Django
  Django -->|STK_Push| Daraja
  Daraja -->|callback_HTTPS| Tunnel
  Tunnel --> Django
```

Cash/card checkout is synchronous. M-Pesa STK is async: initiate → customer PIN → callback → POS poll → sale created.

## Repo map

| Path | Role |
|------|------|
| `backend/myduka/` | Project settings, root URLconf, WSGI/ASGI |
| `backend/duka/` | Business app |
| `backend/duka/models.py` | Domain models |
| `backend/duka/services.py` | Totals, stock helpers, `create_sale_from_cart` |
| `backend/duka/views.py` | HTML pages + JSON APIs |
| `backend/duka/mpesa.py` | Daraja OAuth + STK Push |
| `backend/duka/auth.py` | `role_required`, role→group sync |
| `backend/duka/signals.py` | Post-migrate groups; sync group on user save |
| `backend/duka/static/duka/pos.js` | POS cart, scan, checkout, STK poll |
| `backend/duka/templates/duka/` | Bootstrap templates |
| `backend/run_waitress.py` | Production WSGI server |
| `scripts/setup_shop.ps1` | Guided install |
| `scripts/backup_postgres.ps1` | `pg_dump` helper |
| `docs/` | This documentation |
| `SETUP_SHOP_OWNER.md` | Production handover |

## Request flow — cash checkout

1. `pos.js` builds cart → `POST /api/pos/checkout/`  
2. `api_pos_checkout` → `create_sale_from_cart` (stock check, discount/VAT, `Sale` + `SaleItem`)  
3. Response includes `receipt_url` → `window.open` + print  

## Request flow — M-Pesa STK

1. `POST /api/mpesa/initiate/` — validate cart, create `MpesaPayment` (pending), call Daraja STK  
2. Customer pays on phone  
3. `POST /api/mpesa/callback/` (CSRF-exempt) — on success, create `Sale`, link payment  
4. POS `GET /api/mpesa/status/<id>/` until `success` or `failed`  

If `MPESA_*` is incomplete, STK is off; POS can still record M-Pesa as a **label** via normal checkout.

## AuthZ model

- Custom `User.role`: `admin` | `cashier` | `stock_manager`  
- Views use `@role_required(...)`  
- Django Groups (`Owner`, `Cashier`, `Stock Manager`) sync for Admin permissions  
- Cashiers are not required to be `is_staff`; stock UI is app pages, not Admin  

## Production shape

- **Postgres** Windows service  
- **Waitress** + **WhiteNoise** (`DEBUG=0`, `collectstatic`)  
- **NSSM** to start Waitress on boot  
- **cloudflared** (optional) for public HTTPS callback  

Details: [SETUP_SHOP_OWNER.md](../../SETUP_SHOP_OWNER.md).

## Related docs

- Domain rules: [DOMAIN.md](DOMAIN.md)  
- Payments: [POS_AND_PAYMENTS.md](POS_AND_PAYMENTS.md)  
- Dev workflow: [DEVELOPER.md](DEVELOPER.md)  

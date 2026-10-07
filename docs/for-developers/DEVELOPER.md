# Developer guide

## Local setup

```powershell
.\scripts\setup_shop.ps1 -SkipCollectStatic
# Edit .env (DB password, etc.)
cd backend
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver
```

- App: `http://127.0.0.1:8000/`  
- Admin: `http://127.0.0.1:8000/admin/`  
- Env template: [`.env.example`](../../.env.example)  
- Dependencies: [`requirements.txt`](../../requirements.txt)

Postgres is the default runtime DB. Tests force SQLite in-memory when you run `manage.py test` (see `settings.py`).

## Tests

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py test duka
```

Coverage includes roles, lookup/search, checkout (stock/underpay), void/return stock restore, stock receive, M-Pesa initiate+callback (Daraja mocked).

Add tests next to behavior changes in [`backend/duka/tests.py`](../../backend/duka/tests.py).

## Migrations

```powershell
cd backend
python manage.py makemigrations duka
python manage.py migrate
```

Never edit old migrations that already shipped to a shop PC; add a new migration instead.

## Common extension points

| Goal | Where to touch |
|------|----------------|
| New product field | `models.Product` → migration → Admin → optionally POS JSON |
| New report metric | `views.dashboard` + `dashboard.html` |
| Restrict a page | `@role_required(...)` on the view; update nav in `base.html` |
| Totals / VAT rules | `services.compute_sale_totals` + POS preview in `pos.js` |
| Stock definition | `product_available_stock` — keep void/return adjustments consistent |
| M-Pesa behavior | `mpesa.py` + `api_mpesa_*` views; keep callback idempotent |

## What not to break

1. **Stock formula** — voids/returns must restore via `StockAdjustment`, not by deleting historical `SaleItem` rows.  
2. **Server-side price/stock checks** — never trust client unit prices.  
3. **M-Pesa callback idempotency** — duplicate Safaricom posts must not create two sales.  
4. **Role redirects** — `home` sends admin → dashboard, stock → `/stock/`, else POS.  
5. **ShopSettings singleton** — use `get_solo()`, don’t invent multiple settings rows.

## Useful URLs (app)

Defined in [`backend/duka/urls.py`](../../backend/duka/urls.py):

- Pages: `/`, `/pos/`, `/dashboard/`, `/stock/`, `/sales/`, …  
- APIs: `/api/products/lookup/`, `/api/pos/checkout/`, `/api/mpesa/…`  

## Production notes for developers

- Prefer Waitress on Windows (`run_waitress.py`), not `runserver`.  
- After static/CSS/JS changes with `DEBUG=0`: `collectstatic`.  
- Tunnel hostname must appear in `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.  

Full ops: [SETUP_SHOP_OWNER.md](../../SETUP_SHOP_OWNER.md).  
Architecture: [ARCHITECTURE.md](ARCHITECTURE.md).  
Shop-facing docs (for support calls): [../for-shop/](../for-shop/).

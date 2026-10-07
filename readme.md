# Django Duka (MYDUKA)

Point-of-sale and stock management app for small shops, built with Django.

## Documentation

| Path | Audience |
|------|----------|
| **[docs/README.md](docs/README.md)** | Index (start here) |
| [docs/for-shop/](docs/for-shop/) | Owner, cashier, stock training |
| [docs/for-developers/](docs/for-developers/) | Architecture, domain, payments, contributing |
| [SETUP_SHOP_OWNER.md](SETUP_SHOP_OWNER.md) | Windows install, Waitress, backups, M-Pesa tunnel |

## Current state

Core flows are usable and being hardened toward shop-ready installs:

- Custom user model with roles: `admin`, `cashier`, `stock_manager`
- Models: `Category`, `Product`, `StockEntry`, `StockAdjustment`, `Sale`, `SaleItem`, `SaleReturn`, `ShopSettings`, `MpesaPayment`
- Django Admin for catalog and users
- Role-based app pages: dashboard, POS, stock manager UI, sales history
- POS: barcode lookup, search, discount/VAT, checkout, thermal receipt print
- Voids / partial returns with stock restore
- Optional Lipa Na M-Pesa STK (Daraja) via public HTTPS callback (Cloudflare Tunnel)
- Environment variable loading from root `.env`

## Tech stack

- Django 5.2
- PostgreSQL (default) via Django ORM; SQLite in-memory for `manage.py test`
- Bootstrap + custom static assets
- JavaScript frontend logic for POS
- Waitress + WhiteNoise for Windows production

## Project structure

- `backend/myduka/` - Django project config (`settings.py`, `urls.py`, WSGI/ASGI)
- `backend/duka/` - Main app (models, views, admin, templates, static)
- `backend/run_waitress.py` - Production WSGI entry (Waitress; use on Windows instead of `runserver`)
- `static/` - Shared frontend assets
- `scripts/setup_shop.ps1` - Guided install (venv, deps, migrate, collectstatic)
- `scripts/backup_postgres.ps1` - PostgreSQL backup helper (reads `.env`)
- `.env.example` - Environment variable template
- `SETUP_SHOP_OWNER.md` - Client handover/deployment checklist (Windows production, NSSM, backups, M-Pesa tunnel)
- `docs/` - Shop staff guides and developer docs

## Quick start (local)

```powershell
.\scripts\setup_shop.ps1 -SkipCollectStatic
# Edit .env with your DB password, then:
cd backend
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver
```

Or manually:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open:

- App: `http://127.0.0.1:8000/`
- Admin: `http://127.0.0.1:8000/admin/`

## Tests

From `backend` with the venv activated:

```powershell
python manage.py test duka
```

## Environment variables

Main values used by the app:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `DJANGO_CSRF_TRUSTED_ORIGINS` (HTTPS origins behind Cloudflare Tunnel)
- `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- Optional for Waitress: `DJANGO_BIND`, `DJANGO_PORT`, `DJANGO_WAITRESS_THREADS`
- Optional M-Pesa: `MPESA_ENVIRONMENT`, `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, `MPESA_PASSKEY`, `MPESA_CALLBACK_URL`, `MPESA_TRANSACTION_TYPE`

## Production on Windows (single shop PC)

Follow **[SETUP_SHOP_OWNER.md](SETUP_SHOP_OWNER.md)**. Short version:

```powershell
.\scripts\setup_shop.ps1
cd backend
python run_waitress.py
```

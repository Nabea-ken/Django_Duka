# Django Duka (MYDUKA)

Point-of-sale and stock management app for small shops, built with Django.

## Current state

The Django rewrite is active and usable for core flows:

- Custom user model with roles: `admin`, `cashier`, `stock_manager`
- Core models implemented and migrated:
  - `Category`, `Product`, `StockEntry`, `Sale`, `SaleItem`
- Django Admin configured for all core models (search/filter/list views)
- Role-based navigation:
  - Admin -> dashboard
  - Cashier -> POS
  - Stock manager -> stock entry admin page
- POS API endpoints working:
  - Product lookup by barcode
  - Checkout with stock validation, totals, payment method, receipt generation
- Sales history and receipt detail pages implemented
- Environment variable loading from root `.env` supported

## Tech stack

- Django 5.2
- PostgreSQL (default) via Django ORM
- Bootstrap + custom static assets
- JavaScript frontend logic for POS

## Project structure

- `backend/myduka/` - Django project config (`settings.py`, `urls.py`, WSGI/ASGI)
- `backend/duka/` - Main app (models, views, admin, templates, static)
- `backend/run_waitress.py` - Production WSGI entry (Waitress; use on Windows instead of `runserver`)
- `static/` - Shared frontend assets
- `scripts/backup_postgres.ps1` - PostgreSQL backup helper (reads `.env`)
- `.env.example` - Environment variable template
- `SETUP_SHOP_OWNER.md` - Client handover/deployment checklist (Windows production, NSSM, backups)

## Quick start (local)

1. Create and activate virtual environment
2. Install dependencies
3. Create `.env` from `.env.example`
4. Create PostgreSQL database (default: `myduka_db`)
5. Run migrations
6. Create superuser
7. Start server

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

If port `8000` is busy:

```powershell
python manage.py runserver 8001
```

## Environment variables

Main values used by the app:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `DB_ENGINE`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DB_HOST`
- `DB_PORT`
- Optional for Waitress: `DJANGO_BIND`, `DJANGO_PORT`, `DJANGO_WAITRESS_THREADS`

## Production on Windows (single shop PC)

For `DEBUG=0`, static files, Waitress, auto-start via NSSM, and PostgreSQL backups, follow **[SETUP_SHOP_OWNER.md](SETUP_SHOP_OWNER.md)** sections **12** and **13**. Short version:

```powershell
cd backend
python manage.py collectstatic --noinput
python run_waitress.py
```

## What is still in progress

- Dedicated stock manager web pages (outside admin)
- Rich dashboard charts and deeper reporting
- Broader production hardening (e.g. HTTPS on LAN)

## Legacy Flask code

Older Flask-era files are still present for reference while migration completes:

- `main.py`
- `database.py`
- legacy `templates/` and `static/`

The active backend is Django under `backend/`.
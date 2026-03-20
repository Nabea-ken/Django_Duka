# Shop Owner Setup Guide (Django Duka)

Use this checklist when installing the app for a new shop owner.

## 1) Prerequisites

- Python 3.12+
- PostgreSQL (running)
- Project code on the machine

## 2) Configure environment variables

From the project root:

1. Copy `.env.example` to `.env`
2. Edit `.env` and set real values:
   - `DJANGO_SECRET_KEY`
   - `DJANGO_DEBUG=0` for production
   - `DJANGO_ALLOWED_HOSTS` (domain/IP, comma-separated)
   - `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`

## 3) Create database

Create the PostgreSQL database defined by `DB_NAME` (for example `myduka_db`).

## 4) Install dependencies

From project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 5) Apply schema and create admin account

From `backend`:

```powershell
cd backend
python manage.py migrate
python manage.py sync_role_groups
python manage.py createsuperuser
```

## 6) First login and owner user setup

1. Start server: `python manage.py runserver`
2. Open `/admin/` and log in with superuser credentials.
3. In Users:
   - Ensure owner user has `is_staff=True`
   - Set role to `admin`
   - Keep `is_active=True`
   - Save once and confirm the user was auto-assigned to the `Owner` group
4. Create cashier/stock users and assign roles:
   - `cashier`
   - `stock_manager`
   - Save users and confirm groups auto-map to `Cashier` / `Stock Manager`

## 7) Seed business data

In Admin, add:
- Categories
- Products (with barcode, buying/selling price)
- Opening stock entries (`StockEntry`)

## 8) Smoke test before handover

- Owner can log in and access dashboard.
- Cashier can log in and access POS.
- Product barcode lookup works.
- Checkout creates `Sale` and `SaleItem` rows.
- Sales history displays correctly.

## 9) Post-install verification script (operator checklist)

Use this exact flow after setup, before handing the system to the owner:

1. Start server from `backend`:
   - `python manage.py runserver 8000`
2. Visit `/admin/` and verify:
   - Admin login works
   - At least 1 owner account exists (`role=admin`, `is_staff=True`)
   - At least 1 cashier account exists (`role=cashier`, `is_active=True`)
3. In Admin, verify master data:
   - At least 1 category exists
   - At least 1 product exists with barcode and selling price
   - At least 1 stock entry exists for a test product
4. Log in as cashier and open `/pos/`:
   - Search or scan a valid barcode
   - Add item to cart
   - Complete one cash sale
5. Verify generated records:
   - Sale appears in `/sales/`
   - Sale detail opens and shows line items + totals
   - Admin `Sale` and `SaleItem` records match the receipt
6. Permission checks:
   - Cashier cannot access owner dashboard (`/dashboard/`)
   - Owner can access dashboard and view totals
7. Logout/login sanity:
   - Logout works from owner and cashier sessions
   - Wrong password rejects login correctly

Sign-off rule: hand over only when all steps above pass.

## 10) Production hardening

- `DJANGO_DEBUG=0`
- Strong `DJANGO_SECRET_KEY`
- Strong DB password
- Restrict `DJANGO_ALLOWED_HOSTS`
- Enable HTTPS via reverse proxy
- Set up PostgreSQL backup schedule

## 11) Common issues

- `OperationalError: could not translate host name ...`  
  Check `DB_HOST` typo in `.env` (must be `localhost` or correct server host).

- Connection refused on DB port  
  Verify PostgreSQL service is running and `DB_PORT` is correct.

- `Address already in use` on `runserver`  
  Run on another port (e.g. `python manage.py runserver 8001`) or stop old process.

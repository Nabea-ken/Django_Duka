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

## 4) Install dependencies (guided script)

From project root (recommended):

```powershell
.\scripts\setup_shop.ps1
```

This creates `.venv`, installs requirements, copies `.env` if missing, runs `migrate`, `sync_role_groups`, and `collectstatic`. Use `-SkipCollectStatic` for local DEBUG work, or `-NonInteractive` to skip prompts.

Manual equivalent:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 5) Create admin account

If you used `setup_shop.ps1`, migrations and role groups are already applied. From `backend`:

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py createsuperuser
```

Or, if setting up manually:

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
   - Add item to cart (confirm low-stock banner if reorder level is high)
   - Apply a small discount if desired
   - Complete one cash sale (receipt print window should open)
5. Verify generated records:
   - Sale appears in `/sales/`
   - Sale detail opens and shows line items + totals + VAT/discount
   - Same-day void restores stock; partial return restores selected qty
6. Stock manager:
   - Log in as `stock_manager` → lands on `/stock/`
   - Receive stock for a product without using Django Admin
7. Permission checks:
   - Cashier cannot access owner dashboard (`/dashboard/`)
   - Owner can access dashboard, charts, and CSV export
8. Logout/login sanity:
   - Logout works from owner and cashier sessions
   - Wrong password rejects login correctly
9. Automated tests (on the install PC or your laptop):

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py test duka
```

Sign-off rule: hand over only when all steps above pass.

## 10) Production hardening

- `DJANGO_DEBUG=0`
- Strong `DJANGO_SECRET_KEY`
- Strong DB password
- Restrict `DJANGO_ALLOWED_HOSTS` (include every hostname or LAN IP used in the browser, comma-separated)
- If using Cloudflare Tunnel for M-Pesa, also set `DJANGO_CSRF_TRUSTED_ORIGINS` and include the tunnel hostname in `DJANGO_ALLOWED_HOSTS` (see section **14**)
- LAN HTTP-only is fine for cash-only tills; **M-Pesa STK requires a public HTTPS callback** (Cloudflare Tunnel)
- **Windows PC deployment (no daily `runserver`) and database backups:** see sections **12** and **13**

## 11) Common issues

- `OperationalError: could not translate host name ...`  
  Check `DB_HOST` typo in `.env` (must be `localhost` or correct server host).

- Connection refused on DB port  
  Verify PostgreSQL service is running and `DB_PORT` is correct.

- `Address already in use` on `runserver`  
  Run on another port (e.g. `python manage.py runserver 8001`) or stop old process.

## 12) Windows production: Waitress (no extra hosting cost)

Use this so the app keeps running without starting `runserver` every day. The stack is **PostgreSQL** (service) + **Waitress** (WSGI) + **WhiteNoise** (static files). Gunicorn is not used on Windows; Waitress is the usual choice.

### 12.1 Environment

In `.env` at the project root:

- `DJANGO_DEBUG=0`
- `DJANGO_ALLOWED_HOSTS` — list every way users open the site, for example: `localhost,127.0.0.1,SHOP-PC-NAME,192.168.1.50` (replace with this PC’s name and LAN IPv4 if others on the network use it).
- Optional: `DJANGO_BIND` (default `0.0.0.0` so other PCs on the LAN can connect), `DJANGO_PORT` (default `8000`), `DJANGO_WAITRESS_THREADS` (default `4`).

### 12.2 Collect static files (required when `DEBUG=0`)

From `backend` with the virtual environment activated:

```powershell
cd backend
python manage.py collectstatic --noinput
```

Re-run this after you change CSS/JS/images under the project `static/` folder.

### 12.3 Run manually (smoke test)

```powershell
cd backend
python run_waitress.py
```

Open the app in the browser using a host listed in `DJANGO_ALLOWED_HOSTS`. If other devices on the Wi‑Fi must use the POS, allow the chosen port (default **8000**) in **Windows Defender Firewall** for private networks.

### 12.4 Start on boot (NSSM Windows service)

So nobody has to open PowerShell after a reboot:

1. Install [NSSM](https://nssm.cc/) (Non-Sucking Service Manager) and ensure `python` from your **virtual environment** is used (not a global Python without dependencies).
2. Create a service, for example name `MyDuka`:
   - **Application** (Path): `C:\path\to\project\.venv\Scripts\python.exe`
   - **Arguments**: `run_waitress.py`
   - **Startup directory**: `C:\path\to\project\backend`
3. In NSSM **Environment** (optional): nothing required if `.env` stays at the project root (Django loads it automatically).
4. Set the service **Startup type** to **Automatic** and start it once to verify.
5. On the shop PC, prefer **Power options** that avoid sleep during business hours (or disable sleep on a dedicated till machine). Sleep stops all listeners until the machine wakes.

To update the app later: stop the service, pull/copy new code, `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py collectstatic --noinput`, start the service.

## 13) PostgreSQL backups (what, how often, restore)

### 13.1 Why

The database holds sales, stock, and users. Backups protect against disk failure, accidental deletes, and ransomware. **Cloud hosting is optional**; backups are not.

### 13.2 How (script included)

From the **project root** (with PostgreSQL client tools on `PATH`, especially `pg_dump` — usually under `C:\Program Files\PostgreSQL\<version>\bin`):

```powershell
.\scripts\backup_postgres.ps1
```

This reads `DB_*` from `.env` and writes a timestamped file under `backups\`, e.g. `myduka_20260403_020000.dump` (custom format for `pg_restore`).

### 13.3 How often

| Frequency | Purpose |
|-----------|---------|
| **Daily** (automated) | Minimum sensible schedule for an active POS. Schedule **Task Scheduler** to run the script once per day outside shop hours (e.g. 02:00). |
| **Weekly** | Copy the newest dump to **external media** (USB) or another machine so one bad day does not wipe all copies. |
| **Before upgrades** | Manual backup immediately before migrations or Windows updates. |

**Retention:** keep roughly **7–14 daily** files on disk if space allows; delete older files after confirming newer backups open or restore in a test. Adjust to your risk tolerance.

### 13.4 Automate daily backup (Task Scheduler)

1. Open **Task Scheduler** → **Create Task**.
2. **Triggers:** Daily at a quiet time.
3. **Actions:** Start a program — `powershell.exe`  
   **Arguments:** `-ExecutionPolicy Bypass -File "C:\full\path\to\project\scripts\backup_postgres.ps1"`  
4. Run whether user is logged on or not (may require storing password), or run at first logon if the PC is always logged in for the till.

### 13.5 Restore (operator overview)

Restore on a machine with PostgreSQL and the same major version when possible. Create an empty database if needed, then (example):

```text
pg_restore -h localhost -p 5432 -U your_user -d myduka_db --clean --if-exists path\to\myduka_YYYYMMDD_HHmmss.dump
```

Use the same `DB_*` credentials as in `.env`. Test restores on a **copy** before relying on them after an incident.

### 13.6 Restore drill (do this once after first install)

1. Take a backup with `.\scripts\backup_postgres.ps1`.
2. Create a temporary database (e.g. `myduka_restore_test`).
3. Restore the dump into that database with `pg_restore`.
4. Point a throwaway `.env` / settings at the test DB and confirm you can open Admin and see sales.
5. Drop the test database. Document the date of the successful drill for the shop owner.

## 14) Cloudflare Tunnel (public HTTPS for M-Pesa callbacks)

Safaricom must POST to a **public HTTPS** URL. A shop PC on LAN alone cannot receive STK callbacks. Use [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/) (`cloudflared`).

### 14.1 Quick path (temporary URL for sandbox testing)

1. Install `cloudflared` for Windows.
2. With Waitress listening on `127.0.0.1:8000` (or your `DJANGO_PORT`):

```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```

3. Copy the printed `https://….trycloudflare.com` URL.
4. In `.env`:

```text
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,….trycloudflare.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://….trycloudflare.com
MPESA_CALLBACK_URL=https://….trycloudflare.com/api/mpesa/callback/
```

5. Restart Waitress after changing `.env`.

### 14.2 Named tunnel + NSSM (production shop)

1. Create a Cloudflare account and a named tunnel pointing to `http://127.0.0.1:8000`.
2. Install `cloudflared` as a Windows service (or via NSSM) with **Startup type Automatic**, same as MyDuka.
3. Put the stable hostname into `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `MPESA_CALLBACK_URL`.
4. Register that same callback URL in the shop’s Daraja app.

Django already trusts `X-Forwarded-Proto: https` via `SECURE_PROXY_SSL_HEADER`.

## 15) M-Pesa Daraja STK (per shop)

### 15.1 Whose credentials?

| Stage | Credentials |
|-------|-------------|
| Your sandbox testing | Your Daraja Sandbox app |
| Production shop | **That shop’s** Till or Paybill + their Daraja Consumer Key/Secret + Passkey |

Do not reuse one production shortcode across unrelated shops.

### 15.2 `.env` keys

```text
MPESA_ENVIRONMENT=sandbox
MPESA_CONSUMER_KEY=...
MPESA_CONSUMER_SECRET=...
MPESA_SHORTCODE=...
MPESA_PASSKEY=...
MPESA_CALLBACK_URL=https://your-tunnel-host/api/mpesa/callback/
MPESA_TRANSACTION_TYPE=CustomerBuyGoodsOnline
```

Use `CustomerPayBillOnline` for Paybill shortcodes.

### 15.3 POS behaviour

1. Cashier selects **M-Pesa**, enters customer phone (`2547…` or `07…`).
2. App sends STK Push; customer enters PIN.
3. Safaricom hits `/api/mpesa/callback/`; POS polls until success/fail.
4. On success a `Sale` is created and the receipt print window opens.

If `MPESA_*` is incomplete, STK is disabled (POS shows a warning). Cash and card labels still work; card is recording-only (no terminal integration).

### 15.4 Shop onboarding checklist

1. Shop registers Till/Paybill with Safaricom.
2. Create Daraja app for that shortcode; note Key, Secret, Passkey.
3. Install Cloudflare Tunnel (section 14); set callback URL in Daraja and `.env`.
4. Restart Waitress; run one sandbox or KES 1 live test sale.
5. Confirm `MpesaPayment` and `Sale` rows and stock decrement.

## 16) Shop settings (VAT / receipt)

In Django Admin → **Shop settings**:

- Shop name (printed on receipts)
- VAT percent (applied at checkout)
- Currency label (default KES)
- Receipt footer text

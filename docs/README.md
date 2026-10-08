# MYDUKA documentation

Point-of-sale and stock for a single shop. Pick your path:

## Installing a shop PC

→ **[SETUP_SHOP_OWNER.md](../SETUP_SHOP_OWNER.md)** — environment, Postgres, Waitress, NSSM, backups, Cloudflare Tunnel, M-Pesa Daraja.

Quick install script: [`scripts/setup_shop.ps1`](../scripts/setup_shop.ps1)

## Training shop staff

| Guide | Who |
|-------|-----|
| [for-shop/OWNER_GUIDE.md](for-shop/OWNER_GUIDE.md) | Shop owner / admin |
| [for-shop/CASHIER_CHEATSHEET.md](for-shop/CASHIER_CHEATSHEET.md) | Cashier at the till |
| [for-shop/STOCK_GUIDE.md](for-shop/STOCK_GUIDE.md) | Stock manager |

## Changing the code

| Guide | Topic |
|-------|--------|
| [for-developers/ARCHITECTURE.md](for-developers/ARCHITECTURE.md) | System map and request flows |
| [for-developers/DOMAIN.md](for-developers/DOMAIN.md) | Models, stock math, sale rules |
| [for-developers/POS_AND_PAYMENTS.md](for-developers/POS_AND_PAYMENTS.md) | Cart totals, cash, M-Pesa STK |
| [for-developers/DEVELOPER.md](for-developers/DEVELOPER.md) | Local setup, tests, how to extend |
| [for-developers/ROLES_AND_PERMISSIONS.md](for-developers/ROLES_AND_PERMISSIONS.md) | Roles, staff, superuser, groups |

Root project overview and quick start: **[readme.md](../readme.md)**

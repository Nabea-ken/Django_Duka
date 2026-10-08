# Roles and permissions

This install is one shop. Users are not tied to a second shop. Role decides what they can open. Groups in Admin follow the role and are reset on save.

## Three checkboxes and one role

| Setting | Meaning |
|---------|---------|
| **Role** | `admin` (owner), `cashier`, or `stock_manager`. This is the source of truth. |
| **Staff status** | Can open Django Admin at `/admin/`. Cashiers should leave this off. |
| **Superuser status** | Skips permission checks. Allowed only when the role is **admin**. Saving a cashier or stock manager turns it off. |
| **Active** | Account can log in. |

Role `admin` does not turn Superuser status on by itself. The shop owner should have role **admin**, Staff status on, and Superuser status on so they cannot be locked out of Admin.

## What each role can open

| | Admin | Cashier | Stock manager |
|--|-------|---------|---------------|
| Dashboard and CSV export | Yes | No | No |
| POS | Yes | Yes | No |
| Sales history | All sales | Own sales only | No |
| Same-day void | Yes | Yes, if Shop settings allow it | No |
| Partial return | Yes | Own receipts | No |
| `/stock/` receive and browse | Yes | No | Yes |
| Django Admin users | Yes | No | No |
| Django Admin stock/products | Yes | No | View/add stock if Staff status is on |

## Groups

On every user save, the app removes Owner, Cashier, and Stock Manager, then adds the group that matches the role ([backend/duka/auth.py](../../backend/duka/auth.py)):

| Role | Group | Admin permissions |
|------|--------|-------------------|
| `admin` | Owner | Every permission on the `duka` app |
| `cashier` | Cashier | None |
| `stock_manager` | Stock Manager | View/add/change stock entries, view stock adjustments, view products and categories |

A non-admin user who also has Superuser status still does not get the superuser bypass ([backend/duka/models.py](../../backend/duka/models.py), [backend/duka/auth.py](../../backend/duka/auth.py) `DukaBackend`). Only an admin-role user can open the Users screen ([backend/duka/admin.py](../../backend/duka/admin.py)).

The last active admin cannot remove their own staff status, superuser status, or admin role if nobody else can run Admin.

## Shop staff setup

1. Owner: role `admin`, Staff status on, Superuser status on.
2. Cashier: role `cashier`, Staff status off, Superuser status off.
3. Stock manager: role `stock_manager`. Staff status is optional. They can receive stock on `/stock/` without Admin.

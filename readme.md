MyDuka shopping platform

## Tech stack (legacy vs new)

- **Legacy**: Flask | raw SQL | SCSS | Bootstrap
- **New**: Django | PostgreSQL | Django ORM | Bootstrap | JS barcode scanner

## Phases checklist

- [x] **Phase 1** – Set up new Django project and app (`backend/myduka`, `backend/duka`), connect to PostgreSQL
- [x] **Phase 2** – Define core models: `User` (roles), `Category`, `Product` (with barcode), `StockEntry`, `Sale`, `SaleItem` and run migrations
- [ ] **Phase 3** – Register models in Django Admin and configure nice admin views (search by barcode, filters, etc.)
- [ ] **Phase 4** – Implement authentication & roles in views (admin, cashier, stock manager), basic navigation
- [ ] **Phase 5** – Build POS (checkout) page with:
  - [ ] USB scanner support (barcode input field)
  - [ ] Camera scanner support (html5-qrcode)
  - [ ] Cart management, totals, payment, receipt number generation
- [ ] **Phase 6** – Product & stock management UI (web pages):
  - [ ] CRUD for products (admin only)
  - [ ] Stock receiving, low stock & expiry views (stock manager)
- [ ] **Phase 7** – Dashboard & reports:
  - [ ] Sales/profit charts
  - [ ] Top products, payment breakdown, cashier performance
- [ ] **Phase 8** – Polish & deployment prep (permissions audit, error pages, static files, env config)

## Note about old Flask code

- The previous Flask implementation is kept for reference:
  - `main.py`
  - `database.py`
  - `templates/`
  - `static/`
- The new Django backend lives under `backend/`. You can delete the old Flask code later if you no longer need it, but keeping it for now is useful while rewriting features.
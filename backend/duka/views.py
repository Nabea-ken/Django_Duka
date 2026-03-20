"""
Views (controllers) for the MYDUKA Django app.

NOTE (learning):
- A Django "view" is a function (or class) that takes a request and returns a response.
- We'll use:
  - HTML views for pages (home, POS)
  - JSON views for API endpoints (barcode lookup)
"""

from django.contrib.auth import logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import models
from .auth import role_required


def home(request):
    """
    Landing page.

    NOTE (learning):
    - For now we redirect logged-in users to a sensible default based on role.
    - Later we'll build dedicated dashboards per role.
    """

    if request.user.is_authenticated:
        role = getattr(request.user, "role", None)
        if role == models.User.ROLE_ADMIN:
            return redirect("dashboard")
        if role == models.User.ROLE_STOCK_MANAGER:
            # Avoid redirecting to admin pages the user cannot access.
            if request.user.is_staff and request.user.has_perm("duka.view_stockentry"):
                return redirect("/admin/duka/stockentry/")  # until we build stock pages
            messages.info(
                request,
                "Your account is set as stock manager, but admin stock permissions are missing.",
            )
            return redirect("stock_access_help")
        return redirect("pos")

    return render(request, "duka/home.html")


@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def pos(request):
    """
    Point-of-sale page.

    NOTE (learning):
    - USB barcode scanners behave like a keyboard and often send an Enter key.
    - Camera scanning uses a JS library in the browser (html5-qrcode).
    """

    return render(request, "duka/pos.html")


@require_GET
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_product_lookup(request):
    """
    Lookup a product by barcode.

    Request:
      GET /api/products/lookup/?barcode=5901234123457

    Response:
      { ok: true, product: {...} }

    NOTE (learning):
    - We return a small JSON payload so the POS can fetch product details instantly.
    - We'll also include a simple 'available_stock' computed from StockEntry - SaleItem.
    """

    barcode = (request.GET.get("barcode") or "").strip()
    if not barcode:
        return JsonResponse({"ok": False, "error": "Missing barcode"}, status=400)

    try:
        product = models.Product.objects.get(barcode=barcode, is_active=True)
    except models.Product.DoesNotExist:
        return JsonResponse({"ok": False, "error": "Product not found"}, status=404)

    # Compute available stock: sum(received) - sum(sold)
    stock_in = models.StockEntry.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
    stock_out = models.SaleItem.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
    available_stock = int(stock_in) - int(stock_out)

    return JsonResponse(
        {
            "ok": True,
            "product": {
                "id": product.id,
                "barcode": product.barcode,
                "name": product.name,
                "unit": product.unit,
                "selling_price": str(product.selling_price),
                "available_stock": available_stock,
            },
        }
    )


@require_GET
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_product_search(request):
    """
    Search active products by name or barcode for manual POS fallback.
    """

    query = (request.GET.get("q") or "").strip()
    if len(query) < 2:
        return JsonResponse({"ok": True, "products": []})

    products = (
        models.Product.objects.filter(is_active=True)
        .filter(Q(name__icontains=query) | Q(barcode__icontains=query))
        .order_by("name")[:20]
    )

    return JsonResponse(
        {
            "ok": True,
            "products": [
                {
                    "id": p.id,
                    "barcode": p.barcode,
                    "name": p.name,
                    "unit": p.unit,
                    "selling_price": str(p.selling_price),
                }
                for p in products
            ],
        }
    )


@login_required
def logout_view(request):
    """
    Simple logout view that works via GET.

    NOTE (learning):
    - Django's built-in LogoutView in recent versions may require POST.
    - For a POS where we mainly use server-side sessions, a GET logout is acceptable,
      especially for an internal tool. For public apps, prefer POST + CSRF.
    """

    logout(request)
    return redirect("home")


@login_required
@role_required(models.User.ROLE_ADMIN)
def dashboard(request):
    """
    Simple owner dashboard.

    Shows:
    - today's total sales and number of receipts
    - top 5 products by revenue (all time for now)
    """

    from django.utils import timezone

    today = timezone.now().date()

    today_sales = models.Sale.objects.filter(created_at__date=today)
    today_total = today_sales.aggregate(total=Sum("total_amount"))["total"] or 0
    today_count = today_sales.aggregate(c=Count("id"))["c"] or 0

    # Top products by total revenue (selling_price * quantity)
    top_products = (
        models.SaleItem.objects.values("product__name")
        .annotate(revenue=Sum("subtotal"), qty=Sum("quantity"))
        .order_by("-revenue")[:5]
    )

    context = {
        "today_total": today_total,
        "today_count": today_count,
        "top_products": top_products,
    }
    return render(request, "duka/dashboard.html", context)


@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def sales_history(request):
    """
    Simple sales history page.

    - Admin: sees all sales.
    - Cashier: sees only their own sales.
    """

    qs = models.Sale.objects.select_related("cashier").order_by("-created_at")
    user = request.user
    role = getattr(user, "role", None)
    if role == models.User.ROLE_CASHIER:
        qs = qs.filter(cashier=user)

    return render(request, "duka/sales_history.html", {"sales": qs})


@login_required
def stock_access_help(request):
    """
    Friendly page for stock managers when admin permissions are not yet granted.
    """

    return render(request, "duka/stock_access_help.html")


@login_required
def sale_detail(request, sale_id: int):
    """
    Single receipt detail.

    NOTE (learning):
    - We do a simple role check: cashiers can only see their own sales.
    - Admin can see all.
    """

    from django.shortcuts import get_object_or_404

    sale = get_object_or_404(models.Sale.objects.select_related("cashier"), id=sale_id)
    role = getattr(request.user, "role", None)
    if role == models.User.ROLE_CASHIER and sale.cashier_id != request.user.id:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("You cannot view this receipt.")

    items = sale.items.select_related("product").all()

    return render(request, "duka/sale_detail.html", {"sale": sale, "items": items})


@require_POST
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_pos_checkout(request):
    """
    Create a Sale + SaleItems from the cart.

    Expected JSON body:
    {
      "items": [
        { "product_id": 1, "qty": 2 },
        ...
      ],
      "payment_method": "cash" | "mpesa" | "card",
      "amount_paid": "1000.00"
    }
    """

    import json
    from decimal import Decimal

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    items = payload.get("items") or []
    payment_method = payload.get("payment_method") or models.Sale.PAYMENT_CASH
    amount_paid_str = payload.get("amount_paid") or "0"

    if not items:
        return JsonResponse({"ok": False, "error": "Cart is empty"}, status=400)

    try:
        amount_paid = Decimal(str(amount_paid_str))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid amount_paid"}, status=400)

    # Load products and validate stock + prices on server side
    product_ids = [item.get("product_id") for item in items]
    products = {p.id: p for p in models.Product.objects.filter(id__in=product_ids, is_active=True)}

    line_items = []
    total_amount = Decimal("0.00")

    for raw in items:
        pid = raw.get("product_id")
        qty = int(raw.get("qty") or 0)
        if qty <= 0:
            return JsonResponse({"ok": False, "error": "Quantity must be positive"}, status=400)

        product = products.get(pid)
        if not product:
            return JsonResponse({"ok": False, "error": f"Product {pid} not found"}, status=400)

        # Check stock
        stock_in = models.StockEntry.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
        stock_out = models.SaleItem.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
        available = int(stock_in) - int(stock_out)
        if qty > available:
            return JsonResponse(
                {
                    "ok": False,
                    "error": f"Insufficient stock for {product.name}. Available: {available}, requested: {qty}",
                },
                status=400,
            )

        unit_price = product.selling_price
        subtotal = unit_price * qty
        total_amount += subtotal
        line_items.append((product, qty, unit_price, subtotal))

    if amount_paid < total_amount:
        return JsonResponse(
            {
                "ok": False,
                "error": f"Amount paid ({amount_paid}) is less than total ({total_amount}).",
            },
            status=400,
        )

    change_given = amount_paid - total_amount

    # Generate a simple receipt number
    from django.utils import timezone

    today_str = timezone.now().strftime("%Y%m%d")
    # Count existing sales today for sequence
    today_sales_count = models.Sale.objects.filter(created_at__date=timezone.now().date()).count() + 1
    receipt_number = f"RCP-{today_str}-{today_sales_count:04d}"

    # Wrap DB writes in a transaction so it's all-or-nothing
    with transaction.atomic():
        sale = models.Sale.objects.create(
            receipt_number=receipt_number,
            cashier=request.user,
            total_amount=total_amount,
            amount_paid=amount_paid,
            change_given=change_given,
            payment_method=payment_method,
        )
        for product, qty, unit_price, subtotal in line_items:
            models.SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
            )

    return JsonResponse(
        {
            "ok": True,
            "sale": {
                "id": sale.id,
                "receipt_number": sale.receipt_number,
                "total_amount": str(total_amount),
                "amount_paid": str(amount_paid),
                "change_given": str(change_given),
                "payment_method": payment_method,
            },
        }
    )

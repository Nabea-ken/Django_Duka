"""
Views for the MYDUKA Django app.
"""

import csv
import json
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import models
from .auth import role_required
from .mpesa import MpesaError, initiate_stk_push, mpesa_configured, normalize_phone
from .services import create_sale_from_cart, money, products_below_reorder


def home(request):
    if request.user.is_authenticated:
        role = getattr(request.user, "role", None)
        if role == models.User.ROLE_ADMIN:
            return redirect("dashboard")
        if role == models.User.ROLE_STOCK_MANAGER:
            return redirect("stock_home")
        return redirect("pos")
    return render(request, "duka/home.html")


@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def pos(request):
    settings = models.ShopSettings.get_solo()
    return render(
        request,
        "duka/pos.html",
        {
            "shop_settings": settings,
            "mpesa_enabled": mpesa_configured(),
        },
    )


@require_GET
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_product_lookup(request):
    barcode = (request.GET.get("barcode") or "").strip()
    if not barcode:
        return JsonResponse({"ok": False, "error": "Missing barcode"}, status=400)

    try:
        product = models.Product.objects.get(barcode=barcode, is_active=True)
    except models.Product.DoesNotExist:
        return JsonResponse({"ok": False, "error": "Product not found"}, status=404)

    available_stock = product.available_stock()
    low_stock = available_stock <= product.reorder_level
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
                "reorder_level": product.reorder_level,
                "low_stock": low_stock,
            },
        }
    )


@require_GET
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_product_search(request):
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
                    "available_stock": p.available_stock(),
                    "reorder_level": p.reorder_level,
                    "low_stock": p.available_stock() <= p.reorder_level,
                }
                for p in products
            ],
        }
    )


@login_required
def logout_view(request):
    logout(request)
    return redirect("home")


def _parse_date(value: str | None, default):
    if not value:
        return default
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return default


@login_required
@role_required(models.User.ROLE_ADMIN)
def dashboard(request):
    today = timezone.localdate()
    start = _parse_date(request.GET.get("start"), today - timedelta(days=6))
    end = _parse_date(request.GET.get("end"), today)
    if start > end:
        start, end = end, start

    sales_qs = models.Sale.objects.filter(
        status=models.Sale.STATUS_COMPLETED,
        created_at__date__gte=start,
        created_at__date__lte=end,
    )
    today_sales = models.Sale.objects.filter(
        status=models.Sale.STATUS_COMPLETED,
        created_at__date=today,
    )
    today_total = today_sales.aggregate(total=Sum("total_amount"))["total"] or 0
    today_count = today_sales.count()
    range_total = sales_qs.aggregate(total=Sum("total_amount"))["total"] or 0
    range_count = sales_qs.count()

    top_products = (
        models.SaleItem.objects.filter(sale__in=sales_qs)
        .values("product__name")
        .annotate(revenue=Sum("subtotal"), qty=Sum("quantity"))
        .order_by("-revenue")[:5]
    )

    by_payment = (
        sales_qs.values("payment_method")
        .annotate(total=Sum("total_amount"), count=Count("id"))
        .order_by("payment_method")
    )
    by_cashier = (
        sales_qs.values("cashier__username")
        .annotate(total=Sum("total_amount"), count=Count("id"))
        .order_by("-total")
    )

    profit_items = models.SaleItem.objects.filter(sale__in=sales_qs)
    gross_profit = Decimal("0.00")
    for item in profit_items:
        gross_profit += (item.unit_price - item.buying_price) * item.quantity

    daily = (
        sales_qs.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Sum("total_amount"), count=Count("id"))
        .order_by("day")
    )
    chart_labels = [row["day"].isoformat() for row in daily]
    chart_totals = [float(row["total"] or 0) for row in daily]
    payment_labels = [row["payment_method"] for row in by_payment]
    payment_totals = [float(row["total"] or 0) for row in by_payment]

    low_stock = products_below_reorder()
    recent_sales = sales_qs.select_related("cashier").order_by("-created_at")[:15]
    recent_stock = (
        models.StockEntry.objects.filter(
            created_at__date__gte=start,
            created_at__date__lte=end,
        )
        .select_related("product", "received_by")
        .order_by("-created_at")[:15]
    )

    return render(
        request,
        "duka/dashboard.html",
        {
            "today_total": today_total,
            "today_count": today_count,
            "range_total": range_total,
            "range_count": range_count,
            "gross_profit": money(gross_profit),
            "top_products": top_products,
            "by_payment": by_payment,
            "by_cashier": by_cashier,
            "low_stock": low_stock,
            "recent_sales": recent_sales,
            "recent_stock": recent_stock,
            "start": start,
            "end": end,
            "chart_labels_json": json.dumps(chart_labels),
            "chart_totals_json": json.dumps(chart_totals),
            "payment_labels_json": json.dumps(payment_labels),
            "payment_totals_json": json.dumps(payment_totals),
        },
    )


@login_required
@role_required(models.User.ROLE_ADMIN)
@require_GET
def dashboard_export_csv(request):
    today = timezone.localdate()
    start = _parse_date(request.GET.get("start"), today - timedelta(days=6))
    end = _parse_date(request.GET.get("end"), today)
    sales_qs = (
        models.Sale.objects.filter(
            status=models.Sale.STATUS_COMPLETED,
            created_at__date__gte=start,
            created_at__date__lte=end,
        )
        .select_related("cashier")
        .order_by("created_at")
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="sales_{start}_{end}.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "receipt_number",
            "created_at",
            "cashier",
            "payment_method",
            "subtotal_before_tax",
            "discount_amount",
            "vat_amount",
            "total_amount",
            "amount_paid",
            "change_given",
            "mpesa_receipt",
        ]
    )
    for sale in sales_qs:
        writer.writerow(
            [
                sale.receipt_number,
                sale.created_at.isoformat(),
                sale.cashier.username,
                sale.payment_method,
                sale.subtotal_before_tax,
                sale.discount_amount,
                sale.vat_amount,
                sale.total_amount,
                sale.amount_paid,
                sale.change_given,
                sale.mpesa_receipt,
            ]
        )
    return response


@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def sales_history(request):
    qs = models.Sale.objects.select_related("cashier").order_by("-created_at")
    role = getattr(request.user, "role", None)
    if role == models.User.ROLE_CASHIER:
        qs = qs.filter(cashier=request.user)

    today = timezone.localdate()
    start_raw = (request.GET.get("start") or "").strip()
    end_raw = (request.GET.get("end") or "").strip()
    status = (request.GET.get("status") or "").strip()
    if start_raw:
        qs = qs.filter(created_at__date__gte=_parse_date(start_raw, today))
    if end_raw:
        qs = qs.filter(created_at__date__lte=_parse_date(end_raw, today))
    if status in (models.Sale.STATUS_COMPLETED, models.Sale.STATUS_VOIDED):
        qs = qs.filter(status=status)

    paginator = Paginator(qs, 50)
    page_obj = paginator.get_page(request.GET.get("page") or 1)
    return render(
        request,
        "duka/sales_history.html",
        {
            "page_obj": page_obj,
            "sales": page_obj.object_list,
            "start": start_raw,
            "end": end_raw,
            "status": status,
        },
    )


@login_required
def stock_access_help(request):
    return redirect("stock_home")


@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_STOCK_MANAGER)
def stock_home(request):
    low_stock = products_below_reorder()
    recent = models.StockEntry.objects.select_related("product", "received_by").order_by("-created_at")[:20]
    return render(
        request,
        "duka/stock_home.html",
        {"low_stock": low_stock, "recent_entries": recent},
    )


@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_STOCK_MANAGER)
@require_http_methods(["GET", "POST"])
def stock_receive(request):
    products = models.Product.objects.filter(is_active=True).order_by("name")
    if request.method == "POST":
        try:
            product_id = int(request.POST.get("product_id") or 0)
            quantity = int(request.POST.get("quantity") or 0)
        except ValueError:
            messages.error(request, "Invalid product or quantity.")
            return redirect("stock_receive")
        batch_reference = (request.POST.get("batch_reference") or "").strip()
        expiry_raw = (request.POST.get("expiry_date") or "").strip()
        expiry_date = None
        if expiry_raw:
            try:
                expiry_date = datetime.strptime(expiry_raw, "%Y-%m-%d").date()
            except ValueError:
                messages.error(request, "Invalid expiry date.")
                return redirect("stock_receive")
        product = get_object_or_404(models.Product, id=product_id, is_active=True)
        if quantity <= 0:
            messages.error(request, "Quantity must be positive.")
            return redirect("stock_receive")
        models.StockEntry.objects.create(
            product=product,
            quantity=quantity,
            batch_reference=batch_reference,
            expiry_date=expiry_date,
            received_by=request.user,
        )
        messages.success(
            request,
            f"Received {quantity} × {product.name}. Available now: {product.available_stock()}.",
        )
        return redirect("stock_home")
    return render(request, "duka/stock_receive.html", {"products": products})


@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_STOCK_MANAGER)
def stock_products(request):
    q = (request.GET.get("q") or "").strip()
    products = models.Product.objects.filter(is_active=True).select_related("category").order_by("name")
    if q:
        products = products.filter(Q(name__icontains=q) | Q(barcode__icontains=q))
    rows = [{"product": p, "available": p.available_stock()} for p in products[:200]]
    return render(request, "duka/stock_products.html", {"rows": rows, "q": q})


@login_required
def sale_detail(request, sale_id: int):
    sale = get_object_or_404(models.Sale.objects.select_related("cashier"), id=sale_id)
    role = getattr(request.user, "role", None)
    if role == models.User.ROLE_CASHIER and sale.cashier_id != request.user.id:
        return HttpResponseForbidden("You cannot view this receipt.")
    if role == models.User.ROLE_STOCK_MANAGER:
        return HttpResponseForbidden("You cannot view this receipt.")
    items = sale.items.select_related("product").all()
    shop = models.ShopSettings.get_solo()
    same_day = timezone.localtime(sale.created_at).date() == timezone.localdate()
    cashier_may_void = role == models.User.ROLE_ADMIN or (
        role == models.User.ROLE_CASHIER and shop.allow_cashier_void
    )
    can_void = (
        sale.status == models.Sale.STATUS_COMPLETED
        and same_day
        and cashier_may_void
    )
    can_return = sale.status == models.Sale.STATUS_COMPLETED and role in (
        models.User.ROLE_ADMIN,
        models.User.ROLE_CASHIER,
    )
    return render(
        request,
        "duka/sale_detail.html",
        {
            "sale": sale,
            "items": items,
            "shop": shop,
            "can_void": can_void,
            "can_return": can_return,
            "auto_print": request.GET.get("print") == "1",
        },
    )


@require_POST
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def sale_void(request, sale_id: int):
    sale = get_object_or_404(models.Sale, id=sale_id)
    role = getattr(request.user, "role", None)
    if role == models.User.ROLE_CASHIER and sale.cashier_id != request.user.id:
        return HttpResponseForbidden("You cannot void this receipt.")
    shop = models.ShopSettings.get_solo()
    if role == models.User.ROLE_CASHIER and not shop.allow_cashier_void:
        messages.error(request, "Cashiers cannot void sales. Ask the owner.")
        return redirect("sale_detail", sale_id=sale.id)
    if sale.status != models.Sale.STATUS_COMPLETED:
        messages.error(request, "Sale is already voided.")
        return redirect("sale_detail", sale_id=sale.id)
    if timezone.localtime(sale.created_at).date() != timezone.localdate():
        messages.error(request, "Only same-day sales can be voided. Use a return instead.")
        return redirect("sale_detail", sale_id=sale.id)

    with transaction.atomic():
        for item in sale.items.select_related("product"):
            already_returned = item.returned_quantity
            restore_qty = item.quantity - int(already_returned)
            if restore_qty > 0:
                models.StockAdjustment.objects.create(
                    product=item.product,
                    quantity_delta=restore_qty,
                    reason=models.StockAdjustment.REASON_VOID,
                    related_sale=sale,
                    notes=f"Void {sale.receipt_number}",
                    created_by=request.user,
                )
        sale.status = models.Sale.STATUS_VOIDED
        sale.save(update_fields=["status"])
    messages.success(request, f"Sale {sale.receipt_number} voided and stock restored.")
    return redirect("sale_detail", sale_id=sale.id)


@require_POST
@login_required
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def sale_return(request, sale_id: int):
    sale = get_object_or_404(models.Sale, id=sale_id)
    role = getattr(request.user, "role", None)
    if role == models.User.ROLE_CASHIER and sale.cashier_id != request.user.id:
        return HttpResponseForbidden("You cannot return this receipt.")
    if sale.status != models.Sale.STATUS_COMPLETED:
        messages.error(request, "Cannot return a voided sale.")
        return redirect("sale_detail", sale_id=sale.id)

    try:
        payload = json.loads(request.body.decode("utf-8")) if request.content_type == "application/json" else None
    except json.JSONDecodeError:
        payload = None

    lines = []
    if payload:
        lines = payload.get("items") or []
    else:
        for item in sale.items.all():
            key = f"qty_{item.id}"
            raw = request.POST.get(key)
            if raw:
                try:
                    qty = int(raw)
                except ValueError:
                    continue
                if qty > 0:
                    lines.append({"sale_item_id": item.id, "qty": qty})

    if not lines:
        messages.error(request, "Select at least one item quantity to return.")
        return redirect("sale_detail", sale_id=sale.id)

    try:
        with transaction.atomic():
            sale_return = models.SaleReturn.objects.create(sale=sale, processed_by=request.user)
            for line in lines:
                sale_item = get_object_or_404(models.SaleItem, id=line["sale_item_id"], sale=sale)
                qty = int(line["qty"])
                if qty <= 0:
                    continue
                if qty > sale_item.returnable_quantity:
                    raise ValueError(f"Cannot return more than sold for {sale_item.product.name}")
                models.SaleReturnItem.objects.create(
                    sale_return=sale_return,
                    sale_item=sale_item,
                    quantity=qty,
                )
                models.StockAdjustment.objects.create(
                    product=sale_item.product,
                    quantity_delta=qty,
                    reason=models.StockAdjustment.REASON_RETURN,
                    related_sale=sale,
                    notes=f"Return {sale.receipt_number}",
                    created_by=request.user,
                )
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("sale_detail", sale_id=sale.id)
    messages.success(request, "Return recorded and stock restored.")
    return redirect("sale_detail", sale_id=sale.id)


@require_POST
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_pos_checkout(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    items = payload.get("items") or []
    payment_method = payload.get("payment_method") or models.Sale.PAYMENT_CASH
    amount_paid_str = payload.get("amount_paid") or "0"
    discount_amount = Decimal(str(payload.get("discount_amount") or "0"))
    discount_percent_raw = payload.get("discount_percent")
    discount_percent = Decimal(str(discount_percent_raw)) if discount_percent_raw not in (None, "") else None

    if not items:
        return JsonResponse({"ok": False, "error": "Cart is empty"}, status=400)
    if payment_method == models.Sale.PAYMENT_MPESA and mpesa_configured():
        return JsonResponse(
            {"ok": False, "error": "Use M-Pesa STK endpoint for M-Pesa payments."},
            status=400,
        )

    try:
        amount_paid = Decimal(str(amount_paid_str))
    except (InvalidOperation, TypeError, ValueError):
        return JsonResponse({"ok": False, "error": "Invalid amount_paid"}, status=400)

    try:
        with transaction.atomic():
            sale = create_sale_from_cart(
                user=request.user,
                items=items,
                payment_method=payment_method,
                amount_paid=amount_paid,
                discount_amount=discount_amount,
                discount_percent=discount_percent,
            )
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    return JsonResponse(
        {
            "ok": True,
            "sale": {
                "id": sale.id,
                "receipt_number": sale.receipt_number,
                "total_amount": str(sale.total_amount),
                "amount_paid": str(sale.amount_paid),
                "change_given": str(sale.change_given),
                "payment_method": sale.payment_method,
                "discount_amount": str(sale.discount_amount),
                "vat_amount": str(sale.vat_amount),
                "receipt_url": f"/sales/{sale.id}/?print=1",
            },
        }
    )


@require_POST
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_mpesa_initiate(request):
    if not mpesa_configured():
        return JsonResponse({"ok": False, "error": "M-Pesa STK is not configured on this shop."}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    items = payload.get("items") or []
    phone_raw = payload.get("phone") or ""
    discount_amount = Decimal(str(payload.get("discount_amount") or "0"))
    discount_percent_raw = payload.get("discount_percent")
    discount_percent = Decimal(str(discount_percent_raw)) if discount_percent_raw not in (None, "") else None

    if not items:
        return JsonResponse({"ok": False, "error": "Cart is empty"}, status=400)

    try:
        phone = normalize_phone(phone_raw)
    except MpesaError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    # Pre-validate totals/stock without creating sale yet
    try:
        # Dry-run via create inside atomic then rollback is heavy; reuse create_sale validation path:
        settings = models.ShopSettings.get_solo()
        product_ids = [i.get("product_id") for i in items]
        products = {p.id: p for p in models.Product.objects.filter(id__in=product_ids, is_active=True)}
        line_subtotal = Decimal("0.00")
        for raw in items:
            product = products.get(raw.get("product_id"))
            qty = int(raw.get("qty") or 0)
            if not product or qty <= 0:
                raise ValueError("Invalid cart item")
            if qty > product.available_stock():
                raise ValueError(f"Insufficient stock for {product.name}")
            line_subtotal += product.selling_price * qty
        from .services import compute_sale_totals

        totals = compute_sale_totals(
            line_subtotal,
            discount_amount=discount_amount,
            discount_percent=discount_percent,
            vat_percent=settings.vat_percent,
        )
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    cart_payload = {
        "items": items,
        "discount_amount": str(discount_amount),
        "discount_percent": str(discount_percent) if discount_percent is not None else None,
    }

    payment = models.MpesaPayment.objects.create(
        checkout_request_id=f"pending-{timezone.now().timestamp()}-{request.user.id}",
        phone=phone,
        amount=totals["total_amount"],
        status=models.MpesaPayment.STATUS_PENDING,
        cart_payload=cart_payload,
        cashier=request.user,
    )

    try:
        stk = initiate_stk_push(
            phone=phone,
            amount=totals["total_amount"],
            account_reference=f"DUKA{payment.id}",
            description="Shop sale",
        )
    except MpesaError as exc:
        payment.status = models.MpesaPayment.STATUS_FAILED
        payment.result_desc = str(exc)
        payment.save(update_fields=["status", "result_desc", "updated_at"])
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    payment.checkout_request_id = stk.get("CheckoutRequestID") or payment.checkout_request_id
    payment.merchant_request_id = stk.get("MerchantRequestID") or ""
    payment.result_desc = stk.get("CustomerMessage") or ""
    payment.save(
        update_fields=["checkout_request_id", "merchant_request_id", "result_desc", "updated_at"]
    )

    return JsonResponse(
        {
            "ok": True,
            "payment_id": payment.id,
            "checkout_request_id": payment.checkout_request_id,
            "message": payment.result_desc or "STK push sent. Ask customer to enter PIN.",
        }
    )


@require_GET
@role_required(models.User.ROLE_ADMIN, models.User.ROLE_CASHIER)
def api_mpesa_status(request, payment_id: int):
    payment = get_object_or_404(models.MpesaPayment, id=payment_id, cashier=request.user)
    data = {
        "ok": True,
        "status": payment.status,
        "result_desc": payment.result_desc,
        "mpesa_receipt": payment.mpesa_receipt,
    }
    if payment.sale_id:
        data["sale"] = {
            "id": payment.sale.id,
            "receipt_number": payment.sale.receipt_number,
            "total_amount": str(payment.sale.total_amount),
            "amount_paid": str(payment.sale.amount_paid),
            "change_given": str(payment.sale.change_given),
            "payment_method": payment.sale.payment_method,
            "receipt_url": f"/sales/{payment.sale.id}/?print=1",
        }
    return JsonResponse(data)


@csrf_exempt
@require_POST
def api_mpesa_callback(request):
    """Safaricom STK callback — no session/CSRF; validate payload structure."""
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid JSON"})

    body = payload.get("Body", {}).get("stkCallback", {})
    checkout_id = body.get("CheckoutRequestID") or ""
    result_code = body.get("ResultCode")
    result_desc = body.get("ResultDesc") or ""

    payment = models.MpesaPayment.objects.filter(checkout_request_id=checkout_id).first()
    if not payment:
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

    if payment.status == models.MpesaPayment.STATUS_SUCCESS and payment.sale_id:
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Already processed"})

    if result_code != 0:
        payment.status = models.MpesaPayment.STATUS_FAILED
        payment.result_desc = result_desc
        payment.save(update_fields=["status", "result_desc", "updated_at"])
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

    metadata = {item.get("Name"): item.get("Value") for item in body.get("CallbackMetadata", {}).get("Item", [])}
    mpesa_receipt = str(metadata.get("MpesaReceiptNumber") or "")

    try:
        with transaction.atomic():
            payment = models.MpesaPayment.objects.select_for_update().get(pk=payment.pk)
            if payment.sale_id:
                return JsonResponse({"ResultCode": 0, "ResultDesc": "Already processed"})
            cart = payment.cart_payload or {}
            disc_pct = cart.get("discount_percent")
            sale = create_sale_from_cart(
                user=payment.cashier,
                items=cart.get("items") or [],
                payment_method=models.Sale.PAYMENT_MPESA,
                amount_paid=payment.amount,
                discount_amount=Decimal(str(cart.get("discount_amount") or "0")),
                discount_percent=Decimal(str(disc_pct)) if disc_pct not in (None, "") else None,
                mpesa_checkout_request_id=payment.checkout_request_id,
                mpesa_receipt=mpesa_receipt,
            )
            payment.status = models.MpesaPayment.STATUS_SUCCESS
            payment.result_desc = result_desc
            payment.mpesa_receipt = mpesa_receipt
            payment.sale = sale
            payment.save()
    except Exception as exc:  # noqa: BLE001 — surface failure to cashier via poll
        payment.status = models.MpesaPayment.STATUS_FAILED
        payment.result_desc = str(exc)
        payment.save(update_fields=["status", "result_desc", "updated_at"])

    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

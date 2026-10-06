"""Shared helpers for POS totals and stock."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from . import models


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute_sale_totals(
    line_subtotal: Decimal,
    discount_amount: Decimal = Decimal("0.00"),
    discount_percent: Decimal | None = None,
    vat_percent: Decimal = Decimal("0.00"),
) -> dict[str, Decimal]:
    """
    line_subtotal: sum of qty * unit_price
    discount: either fixed amount or percent of line_subtotal (percent wins if both set meaningfully)
    VAT applied on (line_subtotal - discount).
    """
    subtotal = money(line_subtotal)
    disc = money(discount_amount or 0)
    if discount_percent is not None and Decimal(str(discount_percent)) > 0:
        disc = money(subtotal * Decimal(str(discount_percent)) / Decimal("100"))
    if disc > subtotal:
        disc = subtotal
    taxable = money(subtotal - disc)
    vat = money(taxable * Decimal(str(vat_percent)) / Decimal("100"))
    total = money(taxable + vat)
    return {
        "subtotal_before_tax": taxable,
        "discount_amount": disc,
        "vat_amount": vat,
        "total_amount": total,
    }


def products_below_reorder() -> list[dict[str, Any]]:
    rows = []
    for product in models.Product.objects.filter(is_active=True).order_by("name"):
        available = product.available_stock()
        if available <= product.reorder_level:
            rows.append(
                {
                    "product": product,
                    "available": available,
                    "reorder_level": product.reorder_level,
                }
            )
    return rows


def next_receipt_number() -> str:
    from django.utils import timezone

    today_str = timezone.now().strftime("%Y%m%d")
    today_sales_count = models.Sale.objects.filter(created_at__date=timezone.now().date()).count() + 1
    return f"RCP-{today_str}-{today_sales_count:04d}"


def create_sale_from_cart(
    *,
    user,
    items: list[dict],
    payment_method: str,
    amount_paid: Decimal,
    discount_amount: Decimal = Decimal("0.00"),
    discount_percent: Decimal | None = None,
    mpesa_checkout_request_id: str = "",
    mpesa_receipt: str = "",
) -> models.Sale:
    """Validate stock and create Sale + SaleItems. Caller should wrap in transaction.atomic()."""
    settings = models.ShopSettings.get_solo()
    product_ids = [item.get("product_id") for item in items]
    products = {
        p.id: p for p in models.Product.objects.filter(id__in=product_ids, is_active=True)
    }

    line_items = []
    line_subtotal = Decimal("0.00")

    for raw in items:
        pid = raw.get("product_id")
        qty = int(raw.get("qty") or 0)
        if qty <= 0:
            raise ValueError("Quantity must be positive")
        product = products.get(pid)
        if not product:
            raise ValueError(f"Product {pid} not found")
        available = product.available_stock()
        if qty > available:
            raise ValueError(
                f"Insufficient stock for {product.name}. Available: {available}, requested: {qty}"
            )
        unit_price = product.selling_price
        subtotal = money(unit_price * qty)
        line_subtotal += subtotal
        line_items.append((product, qty, unit_price, product.buying_price, subtotal))

    totals = compute_sale_totals(
        line_subtotal,
        discount_amount=discount_amount,
        discount_percent=discount_percent,
        vat_percent=settings.vat_percent,
    )
    if amount_paid < totals["total_amount"] and payment_method != models.Sale.PAYMENT_MPESA:
        raise ValueError(
            f"Amount paid ({amount_paid}) is less than total ({totals['total_amount']})."
        )
    # For M-Pesa, amount_paid should equal total (STK exact amount).
    if payment_method == models.Sale.PAYMENT_MPESA:
        amount_paid = totals["total_amount"]

    change_given = money(amount_paid - totals["total_amount"])
    if change_given < 0:
        change_given = Decimal("0.00")

    sale = models.Sale.objects.create(
        receipt_number=next_receipt_number(),
        cashier=user,
        subtotal_before_tax=totals["subtotal_before_tax"],
        discount_amount=totals["discount_amount"],
        vat_amount=totals["vat_amount"],
        total_amount=totals["total_amount"],
        amount_paid=money(amount_paid),
        change_given=change_given,
        payment_method=payment_method,
        status=models.Sale.STATUS_COMPLETED,
        mpesa_checkout_request_id=mpesa_checkout_request_id or "",
        mpesa_receipt=mpesa_receipt or "",
    )
    for product, qty, unit_price, buying_price, subtotal in line_items:
        models.SaleItem.objects.create(
            sale=sale,
            product=product,
            quantity=qty,
            unit_price=unit_price,
            buying_price=buying_price,
            subtotal=subtotal,
        )
    return sale

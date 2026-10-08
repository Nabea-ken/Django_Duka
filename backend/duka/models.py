"""
Database models for MYDUKA (Django rewrite).
"""

from decimal import Decimal

from django.contrib.auth.models import AbstractUser, _user_has_module_perms, _user_has_perm
from django.db import models
from django.db.models import Sum


class User(AbstractUser):
    ROLE_ADMIN = "admin"
    ROLE_CASHIER = "cashier"
    ROLE_STOCK_MANAGER = "stock_manager"

    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_CASHIER, "Cashier"),
        (ROLE_STOCK_MANAGER, "Stock Manager"),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_CASHIER,
        help_text="Controls what this user is allowed to do.",
    )

    def has_perm(self, perm, obj=None):
        # Superuser bypass is only for the admin role. A cashier or stock
        # manager with the checkbox on must not be able to edit the owner.
        if self.is_active and self.is_superuser and self.role == self.ROLE_ADMIN:
            return True
        return _user_has_perm(self, perm, obj)

    def has_module_perms(self, app_label):
        if self.is_active and self.is_superuser and self.role == self.ROLE_ADMIN:
            return True
        return _user_has_module_perms(self, app_label)


class ShopSettings(models.Model):
    """Singleton-style shop configuration (use get_solo())."""

    shop_name = models.CharField(max_length=200, default="MYDUKA")
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    till_number = models.CharField(max_length=30, blank=True, help_text="Till or Paybill printed on receipts.")
    vat_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    currency_label = models.CharField(max_length=10, default="KES")
    receipt_footer = models.CharField(max_length=255, blank=True, default="Thank you for shopping with us!")
    timezone = models.CharField(
        max_length=64,
        default="Africa/Nairobi",
        help_text="IANA timezone used for “today” on the dashboard and same-day voids.",
    )
    allow_cashier_void = models.BooleanField(
        default=True,
        help_text="When off, only an admin can void a same-day sale.",
    )

    class Meta:
        verbose_name = "Shop settings"
        verbose_name_plural = "Shop settings"

    def __str__(self) -> str:
        return self.shop_name

    @classmethod
    def get_solo(cls) -> "ShopSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    barcode = models.CharField(
        max_length=64,
        unique=True,
        help_text="Barcode printed on the item (e.g. EAN-13).",
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        null=True,
        blank=True,
    )
    buying_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    reorder_level = models.PositiveIntegerField(
        default=0,
        help_text="If available stock is below this number, show a low-stock alert.",
    )
    unit = models.CharField(max_length=20, default="pcs")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.name} ({self.barcode})"

    def available_stock(self) -> int:
        return product_available_stock(self)


def product_available_stock(product: Product) -> int:
    """Stock in + adjustments − all sale line quantities."""
    stock_in = StockEntry.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
    adjustments = (
        StockAdjustment.objects.filter(product=product).aggregate(q=Sum("quantity_delta"))["q"] or 0
    )
    stock_out = SaleItem.objects.filter(product=product).aggregate(q=Sum("quantity"))["q"] or 0
    return int(stock_in) + int(adjustments) - int(stock_out)


class StockEntry(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="stock_entries")
    quantity = models.PositiveIntegerField()
    batch_reference = models.CharField(max_length=100, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    received_by = models.ForeignKey(
        "duka.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_stock_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.product.name} +{self.quantity} on {self.created_at.date()}"


class StockAdjustment(models.Model):
    REASON_VOID = "void"
    REASON_RETURN = "return"
    REASON_CORRECTION = "correction"
    REASON_CHOICES = [
        (REASON_VOID, "Void restore"),
        (REASON_RETURN, "Customer return"),
        (REASON_CORRECTION, "Manual correction"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="stock_adjustments")
    quantity_delta = models.IntegerField(help_text="Positive restores stock; negative reduces it.")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    related_sale = models.ForeignKey(
        "Sale",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )
    notes = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        "duka.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        sign = "+" if self.quantity_delta >= 0 else ""
        return f"{self.product.name} {sign}{self.quantity_delta} ({self.reason})"


class Sale(models.Model):
    PAYMENT_CASH = "cash"
    PAYMENT_MPESA = "mpesa"
    PAYMENT_CARD = "card"
    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_CASH, "Cash"),
        (PAYMENT_MPESA, "M-Pesa"),
        (PAYMENT_CARD, "Card"),
    ]

    STATUS_COMPLETED = "completed"
    STATUS_VOIDED = "voided"
    STATUS_CHOICES = [
        (STATUS_COMPLETED, "Completed"),
        (STATUS_VOIDED, "Voided"),
    ]

    receipt_number = models.CharField(max_length=50, unique=True)
    cashier = models.ForeignKey("duka.User", on_delete=models.PROTECT, related_name="sales")
    subtotal_before_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    change_given = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default=PAYMENT_CASH)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_COMPLETED)
    mpesa_checkout_request_id = models.CharField(max_length=100, blank=True)
    mpesa_receipt = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Sale {self.receipt_number}"


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sale_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    buying_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Snapshot of product buying price at sale time (for profit reports).",
    )
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product.name} ({self.sale.receipt_number})"

    @property
    def returned_quantity(self) -> int:
        return (
            SaleReturnItem.objects.filter(sale_item=self).aggregate(q=Sum("quantity"))["q"] or 0
        )

    @property
    def returnable_quantity(self) -> int:
        return max(0, self.quantity - int(self.returned_quantity))


class SaleReturn(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="returns")
    processed_by = models.ForeignKey(
        "duka.User",
        on_delete=models.PROTECT,
        related_name="processed_returns",
    )
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Return for {self.sale.receipt_number}"


class SaleReturnItem(models.Model):
    sale_return = models.ForeignKey(SaleReturn, on_delete=models.CASCADE, related_name="items")
    sale_item = models.ForeignKey(SaleItem, on_delete=models.PROTECT, related_name="return_items")
    quantity = models.PositiveIntegerField()

    def __str__(self) -> str:
        return f"Return {self.quantity} x {self.sale_item.product.name}"


class MpesaPayment(models.Model):
    STATUS_PENDING = "pending"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_SUCCESS, "Success"),
        (STATUS_FAILED, "Failed"),
    ]

    checkout_request_id = models.CharField(max_length=100, unique=True, blank=True)
    merchant_request_id = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    result_desc = models.CharField(max_length=255, blank=True)
    mpesa_receipt = models.CharField(max_length=100, blank=True)
    cart_payload = models.JSONField(default=dict)
    cashier = models.ForeignKey("duka.User", on_delete=models.PROTECT, related_name="mpesa_payments")
    sale = models.OneToOneField(
        Sale,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mpesa_payment",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"M-Pesa {self.checkout_request_id or self.pk} ({self.status})"

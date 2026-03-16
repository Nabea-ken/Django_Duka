"""
Database models for MYDUKA (Django rewrite).

NOTE (learning):
- Django models are Python classes that map to database tables.
- After changing models you run:
    python manage.py makemigrations
    python manage.py migrate
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model.

    Why custom?
    - We need roles: admin / cashier / stock_manager.
    - Django's default User doesn't include a "role" field.

    Important:
    - We set AUTH_USER_MODEL = "duka.User" in settings.py.
    - You should do this BEFORE your first migration in a new project.
    """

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


class Category(models.Model):
    """Product category (e.g. Beverages, Snacks, Toiletries)."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    """
    A product in the shop.

    Barcode:
    - This is the key for supermarket-style scanning.
    - Common formats: EAN-13, UPC-A, Code128.
    """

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

    # NOTE (learning): DecimalField is better than float for money.
    buying_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)

    reorder_level = models.PositiveIntegerField(
        default=0,
        help_text="If available stock is below this number, show a low-stock alert.",
    )
    unit = models.CharField(
        max_length=20,
        default="pcs",
        help_text="Unit of measure (pcs, kg, litre, etc).",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Soft delete: disable product but keep history for reports/receipts.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.name} ({self.barcode})"


class StockEntry(models.Model):
    """
    A stock receipt entry (inventory coming in).

    Why track stock entries instead of just a single 'stock_quantity'?
    - Lets us keep history (auditing)
    - Supports expiry dates and batches
    - Makes it easier to reconcile supplier deliveries
    """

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


class Sale(models.Model):
    """
    A POS transaction (receipt).
    One Sale has many SaleItem rows.
    """

    PAYMENT_CASH = "cash"
    PAYMENT_MPESA = "mpesa"
    PAYMENT_CARD = "card"

    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_CASH, "Cash"),
        (PAYMENT_MPESA, "M-Pesa"),
        (PAYMENT_CARD, "Card"),
    ]

    receipt_number = models.CharField(
        max_length=50,
        unique=True,
        help_text="Human readable receipt id, e.g. RCP-20260316-0001.",
    )
    cashier = models.ForeignKey("duka.User", on_delete=models.PROTECT, related_name="sales")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    change_given = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default=PAYMENT_CASH)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Sale {self.receipt_number}"


class SaleItem(models.Model):
    """
    A line item on a receipt.

    NOTE (learning):
    - We store unit_price at time of sale (a snapshot).
      This keeps reports correct even if product price changes later.
    """

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sale_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product.name} ({self.sale.receipt_number})"

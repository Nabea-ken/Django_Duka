from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from . import models


@admin.register(models.User)
class UserAdmin(DjangoUserAdmin):
    """
    Admin view for our custom User model.

    NOTE (learning):
    - list_display controls the columns in the list page.
    - search_fields adds a search box (top-right).
    - list_filter adds filters on the right-hand side.
    """

    # Reuse Django's built-in UserAdmin behavior (password field, permissions, etc.)
    # and just add our custom "role" field to the layout + list display.

    list_display = ("username", "email", "role", "is_active", "is_staff")
    search_fields = ("username", "email")
    list_filter = ("role", "is_active", "is_staff")

    # Add "role" into the existing fieldsets so it shows up in the form.
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Role", {"fields": ("role",)}),
    )


@admin.register(models.Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(models.Product)
class ProductAdmin(admin.ModelAdmin):
    """
    Product admin.

    Key UX choices:
    - search by name OR barcode (fast when scanning and then editing).
    - list_display shows important business info at a glance.
    """

    list_display = (
        "name",
        "barcode",
        "category",
        "selling_price",
        "buying_price",
        "reorder_level",
        "is_active",
    )
    search_fields = ("name", "barcode")
    list_filter = ("category", "is_active")


@admin.register(models.StockEntry)
class StockEntryAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity", "batch_reference", "expiry_date", "received_by", "created_at")
    list_filter = ("product", "expiry_date", "received_by")
    date_hierarchy = "created_at"


class SaleItemInline(admin.TabularInline):
    """
    Inline items so we can see sale lines inside the Sale page.
    """

    model = models.SaleItem
    extra = 0
    readonly_fields = ("product", "quantity", "unit_price", "subtotal")


@admin.register(models.Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("receipt_number", "cashier", "total_amount", "payment_method", "created_at")
    list_filter = ("payment_method", "cashier")
    search_fields = ("receipt_number", "cashier__username")
    date_hierarchy = "created_at"
    inlines = [SaleItemInline]

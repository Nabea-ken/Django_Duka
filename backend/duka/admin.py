from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Permission
from django.utils.html import format_html, format_html_join

from . import models


@admin.register(models.User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_staff")
    search_fields = ("username", "email")
    list_filter = ("role", "is_active", "is_staff")
    readonly_fields = ("effective_permissions_preview",)

    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Role", {"fields": ("role",)}),
        (
            "Effective access preview",
            {
                "fields": ("effective_permissions_preview",),
                "description": "Shows access inherited from groups vs direct user permissions.",
            },
        ),
    )

    def effective_permissions_preview(self, obj):
        if not obj:
            return "Save user first to see effective permissions."

        group_names = list(obj.groups.order_by("name").values_list("name", flat=True))
        direct_perms = obj.user_permissions.order_by("content_type__app_label", "codename")
        group_perm_ids = obj.groups.values_list("permissions__id", flat=True)
        inherited_perms = (
            Permission.objects.filter(id__in=group_perm_ids)
            .exclude(id__in=direct_perms.values_list("id", flat=True))
            .order_by("content_type__app_label", "codename")
        )
        effective_total = direct_perms.count() + inherited_perms.count()

        direct_html = (
            format_html_join(
                "",
                "<li><code>{}</code></li>",
                ((f"{p.content_type.app_label}.{p.codename}",) for p in direct_perms),
            )
            if direct_perms.exists()
            else format_html("<li><em>None</em></li>")
        )

        inherited_html = (
            format_html_join(
                "",
                "<li><code>{}</code> <span style='color:#2e7d32;'>(from group)</span></li>",
                ((f"{p.content_type.app_label}.{p.codename}",) for p in inherited_perms),
            )
            if inherited_perms.exists()
            else format_html("<li><em>None</em></li>")
        )

        return format_html(
            "<div>"
            "<p><strong>Groups</strong>: {}<br><strong>Effective total permissions</strong>: {}</p>"
            "<p><strong>Direct user permissions</strong></p><ul>{}</ul>"
            "<p><strong>Inherited from groups</strong></p><ul>{}</ul>"
            "</div>",
            ", ".join(group_names) if group_names else "None",
            effective_total,
            direct_html,
            inherited_html,
        )

    effective_permissions_preview.short_description = "Effective permissions"


@admin.register(models.ShopSettings)
class ShopSettingsAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "vat_percent", "currency_label")

    def has_add_permission(self, request):
        return not models.ShopSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(models.Product)
class ProductAdmin(admin.ModelAdmin):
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


@admin.register(models.StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity_delta", "reason", "related_sale", "created_by", "created_at")
    list_filter = ("reason",)


class SaleItemInline(admin.TabularInline):
    model = models.SaleItem
    extra = 0
    readonly_fields = ("product", "quantity", "unit_price", "buying_price", "subtotal")


@admin.register(models.Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "cashier",
        "total_amount",
        "payment_method",
        "status",
        "created_at",
    )
    list_filter = ("payment_method", "status", "cashier")
    search_fields = ("receipt_number", "cashier__username", "mpesa_receipt")
    date_hierarchy = "created_at"
    inlines = [SaleItemInline]


@admin.register(models.SaleReturn)
class SaleReturnAdmin(admin.ModelAdmin):
    list_display = ("sale", "processed_by", "created_at")


@admin.register(models.MpesaPayment)
class MpesaPaymentAdmin(admin.ModelAdmin):
    list_display = ("checkout_request_id", "phone", "amount", "status", "cashier", "created_at")
    list_filter = ("status",)
    search_fields = ("checkout_request_id", "mpesa_receipt", "phone")

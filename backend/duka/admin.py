from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Permission
from django.utils.html import format_html, format_html_join

from . import models
from .auth import sync_user_role_group


@admin.register(models.User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    readonly_fields = ("effective_permissions_preview",)

    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Role",
            {
                "fields": ("role",),
                "description": (
                    "Role chooses the managed group (Owner, Cashier, or Stock Manager). "
                    "Saving this form always resets those three groups to match the role. "
                    "Staff status lets someone open Admin. Superuser status only works "
                    "together with the admin role; it is turned off for cashiers and stock managers."
                ),
            },
        ),
        (
            "Effective access preview",
            {
                "fields": ("effective_permissions_preview",),
                "description": "Shows access inherited from groups vs direct user permissions.",
            },
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Role", {"fields": ("role", "is_staff")}),
    )

    def _can_manage_accounts(self, request):
        user = request.user
        return bool(
            user.is_active
            and user.is_staff
            and getattr(user, "role", None) == models.User.ROLE_ADMIN
        )

    def has_module_permission(self, request):
        return self._can_manage_accounts(request)

    def has_view_permission(self, request, obj=None):
        return self._can_manage_accounts(request)

    def has_add_permission(self, request):
        return self._can_manage_accounts(request)

    def has_change_permission(self, request, obj=None):
        return self._can_manage_accounts(request)

    def has_delete_permission(self, request, obj=None):
        return self._can_manage_accounts(request)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        actor = request.user
        if actor.is_superuser and getattr(actor, "role", None) == models.User.ROLE_ADMIN:
            return fieldsets
        hidden = {"groups", "user_permissions"}
        visible = []
        for name, options in fieldsets:
            fields = tuple(field for field in options.get("fields", ()) if field not in hidden)
            if not fields:
                continue
            visible.append((name, {**options, "fields": fields}))
        return visible

    def save_model(self, request, obj, form, change):
        if change and obj.pk == request.user.pk:
            previous = models.User.objects.get(pk=obj.pk)
            kept = []
            if previous.is_superuser and not obj.is_superuser:
                if not models.User.objects.filter(
                    is_active=True,
                    is_superuser=True,
                    role=models.User.ROLE_ADMIN,
                ).exclude(pk=obj.pk).exists():
                    obj.is_superuser = True
                    kept.append("superuser status")
            if previous.is_staff and not obj.is_staff:
                if not models.User.objects.filter(is_active=True, is_staff=True).exclude(pk=obj.pk).exists():
                    obj.is_staff = True
                    kept.append("staff status")
            if previous.role == models.User.ROLE_ADMIN and obj.role != models.User.ROLE_ADMIN:
                if not models.User.objects.filter(
                    is_active=True,
                    is_staff=True,
                    role=models.User.ROLE_ADMIN,
                ).exclude(pk=obj.pk).exists():
                    obj.role = models.User.ROLE_ADMIN
                    kept.append("admin role")
            if kept:
                messages.warning(
                    request,
                    "Kept your own "
                    + ", ".join(kept)
                    + " so this shop is not locked out of Admin.",
                )
        if obj.role != models.User.ROLE_ADMIN and obj.is_superuser:
            obj.is_superuser = False
            messages.warning(
                request,
                "Superuser status was turned off. Only the admin role can be a superuser.",
            )
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        # Admin writes Groups after User.save(), which can wipe the role signal.
        # Re-apply the managed group so Role stays the source of truth.
        sync_user_role_group(form.instance)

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
    list_display = ("shop_name", "phone", "till_number", "timezone", "vat_percent", "allow_cashier_void")
    fields = (
        "shop_name",
        "phone",
        "address",
        "till_number",
        "vat_percent",
        "currency_label",
        "receipt_footer",
        "timezone",
        "allow_cashier_void",
    )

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

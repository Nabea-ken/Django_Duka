"""
Auth helpers for role-based access control (RBAC).

NOTE (learning):
- Django has a built-in permission system (groups/permissions).
- For our app, roles (admin/cashier/stock_manager) are simpler to start with.
- Later, we can migrate to Groups or fine-grained perms if needed.
"""

from functools import wraps

from django.contrib.auth.models import Group, Permission
from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse

from . import models


ROLE_GROUP_MAP = {
    models.User.ROLE_ADMIN: "Owner",
    models.User.ROLE_CASHIER: "Cashier",
    models.User.ROLE_STOCK_MANAGER: "Stock Manager",
}

GROUP_PERMISSION_CODENAMES = {
    "Owner": [
        # Full Duka model access in admin.
        "add_user",
        "change_user",
        "delete_user",
        "view_user",
        "add_category",
        "change_category",
        "delete_category",
        "view_category",
        "add_product",
        "change_product",
        "delete_product",
        "view_product",
        "add_stockentry",
        "change_stockentry",
        "delete_stockentry",
        "view_stockentry",
        "add_sale",
        "change_sale",
        "delete_sale",
        "view_sale",
        "add_saleitem",
        "change_saleitem",
        "delete_saleitem",
        "view_saleitem",
    ],
    "Cashier": [],
    "Stock Manager": [
        "view_stockentry",
        "add_stockentry",
        "change_stockentry",
        "view_product",
        "view_category",
    ],
}

MANAGED_GROUP_NAMES = set(GROUP_PERMISSION_CODENAMES.keys())


def ensure_groups_and_permissions() -> None:
    """
    Ensure our role-mapped groups exist and carry the expected permissions.
    """

    for group_name, permission_codenames in GROUP_PERMISSION_CODENAMES.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        perms = Permission.objects.filter(
            content_type__app_label="duka",
            codename__in=permission_codenames,
        )
        group.permissions.set(perms)


def sync_user_role_group(user: models.User) -> None:
    """
    Keep one managed group membership in sync with the user's role.
    """

    target_group_name = ROLE_GROUP_MAP.get(getattr(user, "role", None))
    user.groups.remove(*user.groups.filter(name__in=MANAGED_GROUP_NAMES))
    if target_group_name:
        target_group, _ = Group.objects.get_or_create(name=target_group_name)
        user.groups.add(target_group)


def backfill_user_role_groups() -> int:
    """
    Apply role->group sync for all existing users.
    Returns number of users processed.
    """

    users = models.User.objects.all().only("id", "role")
    for user in users:
        sync_user_role_group(user)
    return users.count()


def role_required(*roles: str):
    """
    Decorator to restrict a view to users with one of the allowed roles.

    Example:
        @role_required("admin", "cashier")
        def pos(request): ...
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            user = getattr(request, "user", None)
            if not user or not user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            # Our custom user has a 'role' field.
            if getattr(user, "role", None) not in roles:
                # NOTE (learning): For now we return a simple 403 message.
                # Later we can render a nicer template.
                from django.http import HttpResponseForbidden

                return HttpResponseForbidden("You do not have permission to access this page.")

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator



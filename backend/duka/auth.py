"""
Auth helpers for role-based access control (RBAC).

NOTE (learning):
- Django has a built-in permission system (groups/permissions).
- For our app, roles (admin/cashier/stock_manager) are simpler to start with.
- Later, we can migrate to Groups or fine-grained perms if needed.
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse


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



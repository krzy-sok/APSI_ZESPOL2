"""Stable helpers for roles, access control, and User-to-Employee mapping."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def employee_for(user):
    """Return the Employee linked to `user`, or None.

    None for accounts without a link and for anonymous users (no database query).
    """
    if user is None or not user.is_authenticated:
        return None
    return getattr(user, "employee", None)


def is_admin(user):
    """Return True if `user` is an authenticated administrator."""
    return bool(
        user is not None
        and user.is_authenticated
        and (user.is_staff or user.is_superuser)
    )


def admin_required(view_func):
    """Allow only authenticated admins; anonymous users redirect to login, others get 403."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapper

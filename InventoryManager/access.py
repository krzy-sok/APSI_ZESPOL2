"""Stable helpers for mapping a login account to an Employee."""


def employee_for(user):
    """Return the Employee linked to `user`, or None.

    None for accounts without a link and for anonymous users (no database query).
    """
    if user is None or not user.is_authenticated:
        return None
    return getattr(user, "employee", None)

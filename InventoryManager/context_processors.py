from InventoryManager.access import is_admin


def user_role(request):
    return {"is_admin": is_admin(getattr(request, "user", None))}

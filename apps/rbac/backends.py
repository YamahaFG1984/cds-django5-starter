"""Django authorization backend evaluating cached Role -> auth.Permission grants."""

from django.contrib.auth.backends import BaseBackend

from apps.rbac.cache import get_user_role_permissions


class RBACPermissionBackend(BaseBackend):
    """Evaluate Role-based permissions while delegating authentication to accounts backends."""

    def authenticate(self, request, **kwargs):
        return None

    def get_all_permissions(self, user_obj, obj=None) -> set[str]:
        if not getattr(user_obj, "is_active", False) or user_obj.is_anonymous or obj is not None:
            return set()
        if not hasattr(user_obj, "_rbac_perm_cache"):
            user_obj._rbac_perm_cache = set(get_user_role_permissions(user_obj))
        return user_obj._rbac_perm_cache

    def has_perm(self, user_obj, perm: str, obj=None) -> bool:
        if not getattr(user_obj, "is_active", False):
            return False
        return perm in self.get_all_permissions(user_obj, obj=obj)

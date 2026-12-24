"""Redis/cache helpers for per-user effective RBAC permissions (explicit key invalidation)."""

from collections.abc import Iterable

from django.contrib.auth.models import Permission
from django.core.cache import cache

USER_PERMS_TTL_SECONDS = 15 * 60


def user_perms_cache_key(user_id: int) -> str:
    return f"rbac:user_perms:{user_id}"


def get_user_role_permissions(user) -> frozenset[str]:
    """Return cached `app_label.codename` permissions granted via active RBAC roles."""
    if user is None or not getattr(user, "is_authenticated", False) or not user.is_active:
        return frozenset()

    key = user_perms_cache_key(user.pk)
    cached = cache.get(key)
    if cached is not None:
        return frozenset(cached)

    rows = (
        Permission.objects.filter(
            rbac_roles__users=user,
            rbac_roles__is_active=True,
        )
        .values_list("content_type__app_label", "codename")
        .distinct()
    )
    perms = frozenset(f"{app_label}.{codename}" for app_label, codename in rows)
    cache.set(key, sorted(perms), timeout=USER_PERMS_TTL_SECONDS)
    return perms


def invalidate_user_permissions(user_ids: Iterable[int]) -> None:
    """Explicitly evict cached permission sets for the affected users (never KEYS *)."""
    unique_ids = {int(uid) for uid in user_ids if uid is not None}
    if not unique_ids:
        return
    keys = [user_perms_cache_key(uid) for uid in unique_ids]
    cache.delete_many(keys)

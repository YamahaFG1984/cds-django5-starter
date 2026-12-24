"""Optimized read selectors for RBAC user & role management (zero N+1 queries)."""

from collections import defaultdict

from django.contrib.auth.models import Permission
from django.db.models import Count, Q, QuerySet

from apps.accounts.models import User
from apps.rbac.models import Role


def list_users(
    *,
    query: str = "",
    status: str = "",
    role_id: int | None = None,
) -> QuerySet[User]:
    """Return users with prefetched RBAC roles and optional search/status/role filters."""
    qs = User.objects.prefetch_related("rbac_roles").order_by("-date_joined", "-id")

    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(
            Q(username__icontains=clean_q)
            | Q(email__icontains=clean_q)
            | Q(display_name__icontains=clean_q)
            | Q(phone__icontains=clean_q)
        )

    if status == "active":
        qs = qs.filter(is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_active=False)

    if role_id:
        qs = qs.filter(rbac_roles__id=role_id).distinct()

    return qs


def list_roles(*, query: str = "", status: str = "") -> QuerySet[Role]:
    """Return roles annotated with user_count and perm_count in a single SQL query."""
    qs = Role.objects.annotate(
        user_count=Count("users", distinct=True),
        perm_count=Count("permissions", distinct=True),
    ).order_by("-is_builtin", "code")

    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(
            Q(code__icontains=clean_q)
            | Q(name__icontains=clean_q)
            | Q(description__icontains=clean_q)
        )

    if status == "active":
        qs = qs.filter(is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_active=False)

    return qs


def get_grouped_permissions() -> list[tuple[str, list[Permission]]]:
    """Return all Django permissions grouped by app_label for the role matrix UI."""
    perms = Permission.objects.select_related("content_type").order_by(
        "content_type__app_label",
        "content_type__model",
        "codename",
    )
    grouped: dict[str, list[Permission]] = defaultdict(list)
    for perm in perms:
        grouped[perm.content_type.app_label].append(perm)
    return list(grouped.items())

"""Optimized read selectors for data dictionaries and system settings."""

from django.db.models import Count, Q, QuerySet

from apps.sysconfig.models import DictItem, DictType, SystemSetting


def list_dict_types(*, query: str = "", status: str = "") -> QuerySet[DictType]:
    """Return dictionary types annotated with item_count (zero N+1)."""
    qs = DictType.objects.annotate(item_count=Count("items", distinct=True)).order_by("code")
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


def list_dict_items(*, dict_type: DictType, query: str = "") -> QuerySet[DictItem]:
    """Return items belonging to a DictType ordered by sort_order."""
    qs = DictItem.objects.filter(dict_type=dict_type).order_by("sort_order", "id")
    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(Q(value__icontains=clean_q) | Q(label__icontains=clean_q))
    return qs


def list_system_settings(
    *,
    query: str = "",
    value_type: str = "",
) -> QuerySet[SystemSetting]:
    """Return system settings filtered by key/description and optional value_type."""
    qs = SystemSetting.objects.all().order_by("key")
    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(Q(key__icontains=clean_q) | Q(description__icontains=clean_q))
    if value_type in SystemSetting.ValueType.values:
        qs = qs.filter(value_type=value_type)
    return qs

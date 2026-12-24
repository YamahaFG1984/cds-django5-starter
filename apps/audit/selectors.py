"""Optimized read selectors for operational audit logs."""

import datetime

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.audit.models import AuditLog


def list_audit_logs(
    *,
    query: str = "",
    action: str = "",
    target_model: str = "",
    date_from: str = "",
    date_to: str = "",
) -> QuerySet[AuditLog]:
    """Return filtered AuditLog records with select_related('actor')."""
    qs = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")

    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(
            Q(actor_username__icontains=clean_q)
            | Q(action__icontains=clean_q)
            | Q(target_repr__icontains=clean_q)
            | Q(request_id__icontains=clean_q)
        )

    if action:
        qs = qs.filter(action=action.strip())

    if target_model:
        qs = qs.filter(target_model=target_model.strip())

    if date_from:
        try:
            start = datetime.date.fromisoformat(date_from.strip())
            start_dt = timezone.make_aware(datetime.datetime.combine(start, datetime.time.min))
            qs = qs.filter(created_at__gte=start_dt)
        except ValueError:
            pass

    if date_to:
        try:
            end = datetime.date.fromisoformat(date_to.strip())
            end_dt = timezone.make_aware(datetime.datetime.combine(end, datetime.time.max))
            qs = qs.filter(created_at__lte=end_dt)
        except ValueError:
            pass

    return qs


def get_distinct_actions() -> list[str]:
    return list(AuditLog.objects.order_by("action").values_list("action", flat=True).distinct())


def get_distinct_target_models() -> list[str]:
    return list(
        AuditLog.objects.exclude(target_model="")
        .order_by("target_model")
        .values_list("target_model", flat=True)
        .distinct()
    )

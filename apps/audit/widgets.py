"""Self-registered dashboard widget displaying recent operational audit activity."""

import datetime

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.audit.models import AuditLog
from apps.core.registry import DashboardWidget, dashboard_registry


def _recent_audit_context(user) -> dict:
    since = timezone.now() - datetime.timedelta(days=7)
    recent_count = AuditLog.objects.filter(created_at__gte=since).count()
    recent_logs = list(AuditLog.objects.select_related("actor")[:5])
    return {
        "recent_count": recent_count,
        "recent_logs": recent_logs,
    }


dashboard_registry.register(
    DashboardWidget(
        key="audit.recent_activity",
        title=_("近期操作审计"),
        template_name="audit/widgets/recent_activity.html",
        get_context=_recent_audit_context,
        permission="audit.view_auditlog",
        order=30,
        col_span=2,
    )
)

"""Self-registered dashboard widget for apps.demo (disappears when app is removed)."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import DashboardWidget, dashboard_registry
from apps.demo.models import Announcement


def _announcement_widget_context(user) -> dict:
    return {
        "total_count": Announcement.objects.count(),
        "published_count": Announcement.objects.filter(is_published=True).count(),
        "latest": list(
            Announcement.objects.filter(is_published=True).order_by("-is_pinned", "-created_at")[:3]
        ),
    }


dashboard_registry.register(
    DashboardWidget(
        key="demo.announcements",
        title=_("系统公告动态"),
        template_name="demo/widgets/announcement_stats.html",
        get_context=_announcement_widget_context,
        permission="demo.view_announcement",
        order=40,
        col_span=2,
    )
)

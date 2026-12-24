"""Self-registered RBAC overview widget for the pluggable Dashboard."""

from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.core.registry import DashboardWidget, dashboard_registry
from apps.rbac.models import Role


def _rbac_overview_context(user) -> dict:
    return {
        "total_users": User.objects.count(),
        "active_users": User.objects.filter(is_active=True).count(),
        "total_roles": Role.objects.filter(is_active=True).count(),
    }


dashboard_registry.register(
    DashboardWidget(
        key="rbac.overview",
        title=_("账号与角色概览"),
        template_name="rbac/widgets/overview.html",
        get_context=_rbac_overview_context,
        permission="accounts.view_user",
        order=10,
        col_span=1,
    )
)

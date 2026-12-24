"""Self-registered sysconfig summary widget for the pluggable Dashboard."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import DashboardWidget, dashboard_registry
from apps.sysconfig.models import DictType, SystemSetting


def _sysconfig_summary_context(user) -> dict:
    return {
        "dict_count": DictType.objects.filter(is_active=True).count(),
        "setting_count": SystemSetting.objects.count(),
    }


dashboard_registry.register(
    DashboardWidget(
        key="sysconfig.summary",
        title=_("字典与配置中心"),
        template_name="sysconfig/widgets/summary.html",
        get_context=_sysconfig_summary_context,
        permission="sysconfig.view_systemsetting",
        order=20,
        col_span=1,
    )
)

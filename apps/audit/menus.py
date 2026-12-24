"""Self-registered navigation entry for operational audit logs."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import MenuItem, menu_registry

menu_registry.register(
    MenuItem(
        key="audit.logs",
        group="system",
        group_label=_("系统管理"),
        group_order=50,
        label=_("审计日志"),
        url_name="audit:log_list",
        icon="file-text",
        permission="audit.view_auditlog",
        order=50,
    )
)

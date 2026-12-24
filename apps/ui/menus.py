"""Self-registered core navigation entries for apps.ui."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import MenuItem, menu_registry

menu_registry.register(
    MenuItem(
        key="ui.home",
        group="workspace",
        group_label=_("工作台"),
        group_order=10,
        label=_("系统概览"),
        url_name="ui:home",
        icon="home",
        permission=None,
        order=10,
    )
)

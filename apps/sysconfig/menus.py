"""Self-registered navigation entries for data dictionaries and system settings."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import MenuItem, menu_registry

menu_registry.register(
    MenuItem(
        key="sysconfig.dicts",
        group="system",
        group_label=_("系统管理"),
        group_order=50,
        label=_("数据字典"),
        url_name="sysconfig:dict_list",
        icon="book",
        permission="sysconfig.view_dicttype",
        order=30,
    )
)

menu_registry.register(
    MenuItem(
        key="sysconfig.settings",
        group="system",
        group_label=_("系统管理"),
        group_order=50,
        label=_("系统配置"),
        url_name="sysconfig:setting_list",
        icon="settings",
        permission="sysconfig.view_systemsetting",
        order=40,
    )
)

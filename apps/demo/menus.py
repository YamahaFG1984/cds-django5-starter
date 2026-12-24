"""Self-registered sidebar menu for apps.demo (disappears automatically when app is removed)."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import MenuItem, menu_registry

menu_registry.register(
    MenuItem(
        key="demo.announcements",
        group="business",
        group_label=_("业务演示"),
        group_order=20,
        label=_("系统公告"),
        url_name="demo:announcement_list",
        icon="megaphone",
        permission="demo.view_announcement",
        order=10,
    )
)

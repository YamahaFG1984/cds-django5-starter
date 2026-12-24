"""Self-registered RBAC navigation entries (zero edits to core layout templates)."""

from django.utils.translation import gettext_lazy as _

from apps.core.registry import MenuItem, menu_registry

menu_registry.register(
    MenuItem(
        key="rbac.users",
        group="system",
        group_label=_("系统管理"),
        group_order=50,
        label=_("用户管理"),
        url_name="rbac:user_list",
        icon="users",
        permission="accounts.view_user",
        order=10,
    )
)

menu_registry.register(
    MenuItem(
        key="rbac.roles",
        group="system",
        group_label=_("系统管理"),
        group_order=50,
        label=_("角色管理"),
        url_name="rbac:role_list",
        icon="shield",
        permission="rbac.view_role",
        order=20,
    )
)

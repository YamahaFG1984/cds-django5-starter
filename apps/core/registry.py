"""Declarative plugin registries for zero-invasion menus and dashboard widgets (ADR-008)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from threading import RLock
from typing import Any

from django.urls import NoReverseMatch, reverse


@dataclass(frozen=True, slots=True)
class MenuItem:
    """A single sidebar navigation entry registered by a platform or business app."""

    key: str
    label: Any
    url_name: str
    group: str = "main"
    group_label: Any = ""
    group_order: int = 100
    icon: str = "dot"
    permission: str | None = None
    order: int = 100
    badge_callback: Callable[[Any], str | int | None] | None = None


@dataclass(slots=True)
class ResolvedMenuItem:
    """MenuItem resolved against the current user and request path."""

    key: str
    label: str
    url: str
    icon: str
    is_active: bool = False
    badge: str | int | None = None


@dataclass(slots=True)
class ResolvedMenuGroup:
    """Ordered group of resolved menu items for template rendering."""

    key: str
    label: str
    order: int
    items: list[ResolvedMenuItem] = field(default_factory=list)


class MenuRegistry:
    """Thread-safe, idempotent registry for sidebar navigation items."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._items: dict[str, MenuItem] = {}

    def register(self, item: MenuItem) -> None:
        with self._lock:
            self._items[item.key] = item

    def unregister(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def all_items(self) -> list[MenuItem]:
        with self._lock:
            return sorted(
                self._items.values(),
                key=lambda item: (item.group_order, item.group, item.order, item.key),
            )

    def get_grouped_for_user(
        self,
        user: Any,
        *,
        current_path: str = "",
    ) -> list[ResolvedMenuGroup]:
        """Return permission-filtered, ordered menu groups for the given user."""
        groups: dict[str, ResolvedMenuGroup] = {}

        for item in self.all_items():
            if item.permission and not _user_has_perm(user, item.permission):
                continue

            try:
                url = reverse(item.url_name)
            except NoReverseMatch:
                continue

            is_active = _is_path_active(current_path, url)
            badge = item.badge_callback(user) if item.badge_callback else None

            if item.group not in groups:
                groups[item.group] = ResolvedMenuGroup(
                    key=item.group,
                    label=str(item.group_label or item.group),
                    order=item.group_order,
                )

            groups[item.group].items.append(
                ResolvedMenuItem(
                    key=item.key,
                    label=str(item.label),
                    url=url,
                    icon=item.icon,
                    is_active=is_active,
                    badge=badge,
                )
            )

        return sorted(groups.values(), key=lambda g: (g.order, g.key))


@dataclass(frozen=True, slots=True)
class DashboardWidget:
    """A pluggable dashboard card registered by any app via widgets.py."""

    key: str
    title: Any
    template_name: str
    get_context: Callable[[Any], dict[str, Any]]
    permission: str | None = None
    order: int = 100
    col_span: int = 1


class DashboardWidgetRegistry:
    """Thread-safe, idempotent registry for pluggable dashboard widgets."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._widgets: dict[str, DashboardWidget] = {}

    def register(self, widget: DashboardWidget) -> None:
        with self._lock:
            self._widgets[widget.key] = widget

    def unregister(self, key: str) -> None:
        with self._lock:
            self._widgets.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._widgets.clear()

    def get_for_user(self, user: Any) -> list[DashboardWidget]:
        with self._lock:
            widgets = sorted(
                self._widgets.values(),
                key=lambda w: (w.order, w.key),
            )
        return [w for w in widgets if not w.permission or _user_has_perm(user, w.permission)]


def _user_has_perm(user: Any, perm: str) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return bool(user.has_perm(perm))


def _is_path_active(current_path: str, item_url: str) -> bool:
    if not current_path:
        return False
    if item_url == "/":
        return current_path == "/"
    return current_path == item_url or current_path.startswith(item_url.rstrip("/") + "/")


menu_registry = MenuRegistry()
dashboard_registry = DashboardWidgetRegistry()

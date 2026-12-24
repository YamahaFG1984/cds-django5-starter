"""Template context processors supplying zero-invasion sidebar menus and shell state."""

from django.http import HttpRequest

from apps.core.context import get_request_context
from apps.core.registry import menu_registry

UI_THEMES: tuple[tuple[str, str], ...] = (
    ("light", "浅色 Light"),
    ("dark", "深色 Dark"),
    ("corporate", "商务 Corporate"),
    ("cupcake", "柔和 Cupcake"),
    ("dim", "夜间 Dim"),
)


def admin_shell(request: HttpRequest) -> dict:
    """Inject permission-filtered sidebar menu groups, themes, and request_id."""
    ctx = get_request_context()
    request_id = ctx.request_id if ctx else getattr(request, "request_id", "")
    return {
        "sidebar_menu_groups": menu_registry.get_grouped_for_user(
            getattr(request, "user", None),
            current_path=request.path,
        ),
        "ui_themes": UI_THEMES,
        "current_request_id": request_id,
    }

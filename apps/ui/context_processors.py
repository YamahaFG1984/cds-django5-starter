"""Template context processors supplying zero-invasion sidebar menus, branding, and shell state."""

from pathlib import Path

from django.apps import apps as django_apps
from django.conf import settings
from django.db import DatabaseError
from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse
from django.utils.functional import SimpleLazyObject

from apps.core.context import get_request_context
from apps.core.registry import menu_registry

UI_THEMES: tuple[tuple[str, str], ...] = (
    ("cds-light", "商务浅色 (默认)"),
    ("cds-dark", "深邃夜色"),
    ("corporate", "经典商务"),
    ("dim", "柔和夜间"),
    ("light", "原生浅色"),
)

_BRAND_KEYS: tuple[tuple[str, str, str, str], ...] = (
    # (context_field, sysconfig_key, settings_attr, fallback)
    ("name", "site_name", "SITE_NAME", "CDS Starter"),
    ("title", "site_title", "SITE_TITLE", "CDS 管理控制台"),
    ("subtitle", "site_subtitle", "SITE_SUBTITLE", "Django 5.2 LTS · 安全认证中心"),
    ("logo_text", "site_logo_text", "SITE_LOGO_TEXT", "D5"),
    ("logo_url", "site_logo_url", "SITE_LOGO_URL", ""),
    ("footer_text", "site_footer_text", "SITE_FOOTER_TEXT", "Django 5.2 LTS · HAT Stack"),
)


def _sanitize_logo_url(url: str) -> str:
    """Allow only safe relative paths ('/...') or http(s) URLs to prevent XSS."""
    clean = (url or "").strip()
    if not clean:
        return ""
    if clean.startswith("/") and not clean.startswith("//"):
        return clean
    lower = clean.lower()
    if lower.startswith(("https://", "http://")):
        return clean
    return ""


def _load_runtime_brand_overrides() -> dict[str, str]:
    """Fetch all site_* overrides in a single cached call; safely degrade if DB unavailable."""
    if not django_apps.is_installed("apps.sysconfig"):
        return {}
    try:
        from apps.sysconfig.cache import get_site_brand_overrides

        return get_site_brand_overrides()
    except (DatabaseError, ImportError, OSError, RuntimeError):
        return {}


def get_site_brand() -> dict[str, str]:
    """Resolve branding with precedence: SystemSetting (runtime) > settings.SITE_* > defaults."""
    overrides = _load_runtime_brand_overrides()
    brand: dict[str, str] = {}
    for field, sys_key, attr, fallback in _BRAND_KEYS:
        if field == "logo_url":
            env_default = str(getattr(settings, attr, "") or "").strip()
            raw = overrides.get(sys_key, env_default)
            brand[field] = _sanitize_logo_url(raw)
        else:
            env_default = str(getattr(settings, attr, fallback) or fallback).strip()
            brand[field] = overrides.get(sys_key, env_default)
    return brand


def _build_command_palette_items(
    menu_groups: list,
    user: object,
) -> list[dict[str, str]]:
    """Build permission-filtered menu entries for the Cmd/Ctrl+K command palette."""
    items: list[dict[str, str]] = []
    for group in menu_groups:
        for item in group.items:
            items.append(
                {
                    "label": str(item.label),
                    "group": str(group.label),
                    "url": str(item.url),
                    "keywords": f"{group.label} {item.label} {item.key}".lower(),
                }
            )
    if getattr(user, "is_authenticated", False):
        for label, url_name, kw in (
            ("个人中心", "accounts:profile", "profile account 个人 资料 头像"),
            ("修改密码", "accounts:password_change", "password security 密码 安全"),
        ):
            try:
                url = reverse(url_name)
            except NoReverseMatch:
                continue
            items.append({"label": label, "group": "账号", "url": url, "keywords": kw})
    return items


def _get_dev_asset_version() -> str:
    """Return mtime-based cache-buster token in DEBUG mode (prod uses WhiteNoise hashes)."""
    if not settings.DEBUG:
        return ""
    base = Path(settings.BASE_DIR) / "static"
    mtimes: list[int] = []
    for rel in ("css/app.css", "js/app.js"):
        asset = base / rel
        if asset.exists():
            mtimes.append(int(asset.stat().st_mtime))
    return str(max(mtimes)) if mtimes else ""


def admin_shell(request: HttpRequest) -> dict:
    """Inject permission-filtered sidebar menu groups, themes, branding, and request_id."""
    ctx = get_request_context()
    request_id = ctx.request_id if ctx else getattr(request, "request_id", "")
    user = getattr(request, "user", None)
    menu_groups = menu_registry.get_grouped_for_user(
        user,
        current_path=request.path,
    )
    return {
        "sidebar_menu_groups": menu_groups,
        "command_palette_items": _build_command_palette_items(menu_groups, user),
        "ui_themes": UI_THEMES,
        "site_brand": SimpleLazyObject(get_site_brand),
        "dev_asset_version": _get_dev_asset_version(),
        "current_request_id": request_id,
    }

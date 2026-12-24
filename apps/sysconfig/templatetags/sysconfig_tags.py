"""Template tags for rendering dictionary badges and safe non-secret settings."""

from typing import Any

from django import template
from django.utils.html import format_html

from apps.sysconfig.cache import get_dict_item, get_setting
from apps.sysconfig.models import BadgeStyle

register = template.Library()

_ALLOWED_STYLES = frozenset(BadgeStyle.values)


@register.simple_tag
def dict_badge(code: str, value: Any, default_label: str = "") -> str:
    """Render a DaisyUI badge by looking up a cached DictItem."""
    item = get_dict_item(code, value)
    if item:
        label = item["label"]
        style = item["badge_style"] if item["badge_style"] in _ALLOWED_STYLES else "neutral"
    else:
        label = default_label or ("" if value is None else str(value))
        style = "ghost"
    return format_html('<span class="badge badge-{} badge-sm">{}</span>', style, label)


@register.simple_tag
def sys_setting(key: str, default: Any = "") -> Any:
    """Read a cached non-secret SystemSetting in templates (never leaks secrets)."""
    return get_setting(key, default=default, include_secret=False)

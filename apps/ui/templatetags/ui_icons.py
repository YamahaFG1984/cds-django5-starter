"""Offline-safe inline SVG icons for DaisyUI navigation and UI components."""

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

_ICON_PATHS: dict[str, str] = {
    "home": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6.5h-5V21H4a1 1 0 0 1-1-1v-9.5z"/>'
    ),
    "users": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>'
        '<circle cx="9" cy="7" r="4"/>'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M23 21v-2a4 4 0 0 0-3-3.87"/>'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M16 3.13a4 4 0 0 1 0 7.75"/>'
    ),
    "shield": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
    ),
    "settings": (
        '<circle cx="12" cy="12" r="3"/>'
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06'
        "a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09"
        "A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83"
        "l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09"
        "A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83"
        "l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09"
        "a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83"
        "l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.604.852.997 1.51 1H21a2 2 0 1 1 0 4"
        'h-.09a1.65 1.65 0 0 0-1.51 1z"/>'
    ),
    "book": (
        '<path stroke-linecap="round" stroke-linejoin="round" d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>'
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'
    ),
    "file-text": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<line x1="16" y1="13" x2="8" y2="13"/>'
        '<line x1="16" y1="17" x2="8" y2="17"/>'
    ),
    "megaphone": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/>'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M15.5 8.5a5 5 0 0 1 0 7"/>'
    ),
    "menu": (
        '<line x1="3" y1="6" x2="21" y2="6"/>'
        '<line x1="3" y1="12" x2="21" y2="12"/>'
        '<line x1="3" y1="18" x2="21" y2="18"/>'
    ),
    "panel-left": (
        '<rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/>'
    ),
    "palette": (
        '<circle cx="12" cy="12" r="9"/>'
        '<circle cx="9" cy="10" r="1"/>'
        '<circle cx="15" cy="10" r="1"/>'
        '<circle cx="12" cy="7.5" r="1"/>'
    ),
    "download": (
        '<path stroke-linecap="round" stroke-linejoin="round" '
        'd="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "search": ('<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>'),
    "plus": ('<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>'),
    "grip-vertical": (
        '<circle cx="9" cy="6" r="1.25" fill="currentColor" stroke="none"/>'
        '<circle cx="15" cy="6" r="1.25" fill="currentColor" stroke="none"/>'
        '<circle cx="9" cy="12" r="1.25" fill="currentColor" stroke="none"/>'
        '<circle cx="15" cy="12" r="1.25" fill="currentColor" stroke="none"/>'
        '<circle cx="9" cy="18" r="1.25" fill="currentColor" stroke="none"/>'
        '<circle cx="15" cy="18" r="1.25" fill="currentColor" stroke="none"/>'
    ),
    "calendar": (
        '<rect x="3" y="4" width="18" height="18" rx="2"/>'
        '<line x1="16" y1="2" x2="16" y2="6"/>'
        '<line x1="8" y1="2" x2="8" y2="6"/>'
        '<line x1="3" y1="10" x2="21" y2="10"/>'
    ),
    "dot": '<circle cx="12" cy="12" r="4"/>',
}


@register.simple_tag
def ui_icon(name: str, css_class: str = "w-5 h-5") -> str:
    """Render a crisp inline SVG icon by symbolic name."""
    inner = _ICON_PATHS.get(name, _ICON_PATHS["dot"])
    return format_html(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.8" class="{}" aria-hidden="true">{}</svg>',
        css_class,
        mark_safe(inner),
    )

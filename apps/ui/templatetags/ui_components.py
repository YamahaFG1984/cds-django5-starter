"""Reusable DaisyUI v5 + HTMX UI component template tags (M5 CRUD Kit)."""

from django import forms, template

register = template.Library()

_VALID_BADGE_STYLES = frozenset(
    {
        "primary",
        "secondary",
        "accent",
        "info",
        "success",
        "warning",
        "error",
        "ghost",
        "neutral",
        "outline",
    }
)


def _normalize_badge_class(style: str) -> str:
    clean = (style or "neutral").strip().lower()
    if clean.startswith("badge-"):
        clean = clean.removeprefix("badge-")
    if clean not in _VALID_BADGE_STYLES:
        clean = "neutral"
    return f"badge-{clean}"


@register.simple_tag
def querystring_url(request, **updates) -> str:
    """Build a URL query string preserving active filters while applying overrides."""
    params = request.GET.copy() if request is not None else {}
    params.pop("export", None)
    for key, val in updates.items():
        if val is None or val == "":
            params.pop(key, None)
        else:
            params[key] = str(val)
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"


@register.simple_tag
def sort_url(request, field: str, active_sort: str = "") -> str:
    """Toggle ascending/descending sort for a column while preserving filters and resetting page."""
    next_sort = f"-{field}" if active_sort == field else field
    return querystring_url(request, sort=next_sort, page=None)


@register.simple_tag
def sort_indicator(active_sort: str, field: str) -> str:
    """Return a compact visual arrow indicating current column sort direction."""
    if active_sort == field:
        return "↑"
    if active_sort == f"-{field}":
        return "↓"
    return "⇅"


@register.simple_tag
def export_csv_url(request) -> str:
    """Build a CSV export URL preserving all active filters and sort order."""
    return querystring_url(request, page=None, export="csv")


@register.inclusion_tag("components/form_field.html")
def ui_field(field) -> dict:
    """Render a Django BoundField with consistent DaisyUI styling and error display."""
    is_checkbox = isinstance(field.field.widget, forms.CheckboxInput)
    return {
        "field": field,
        "is_checkbox": is_checkbox,
        "is_required": bool(field.field.required),
    }


@register.inclusion_tag("components/badge.html")
def ui_badge(text: str, style: str = "neutral", size: str = "sm") -> dict:
    """Render a standardized DaisyUI badge."""
    size_cls = f"badge-{size}" if size in {"xs", "sm", "md", "lg"} else "badge-sm"
    return {
        "text": text,
        "badge_class": f"{_normalize_badge_class(style)} {size_cls}",
    }


@register.inclusion_tag("components/stat_card.html")
def ui_stat(title: str, value, desc: str = "", color: str = "primary") -> dict:
    """Render a standardized DaisyUI stat card."""
    color_cls = (
        f"text-{color}"
        if color in {"primary", "secondary", "accent", "info", "success", "warning", "error"}
        else "text-primary"
    )
    return {
        "title": title,
        "value": value,
        "desc": desc,
        "color_class": color_cls,
    }


@register.inclusion_tag("components/empty_state.html")
def ui_empty(title: str = "暂无数据", desc: str = "", colspan: int = 0) -> dict:
    """Render a clean empty state either standalone or inside a table row."""
    return {"title": title, "desc": desc, "colspan": colspan}


@register.inclusion_tag("components/pagination.html", takes_context=True)
def ui_pagination(context, page_obj, target_id: str) -> dict:
    """Render an HTMX-aware pagination footer preserving all active query parameters."""
    request = context.get("request")
    prev_url = (
        querystring_url(request, page=page_obj.previous_page_number())
        if page_obj and page_obj.has_previous()
        else ""
    )
    next_url = (
        querystring_url(request, page=page_obj.next_page_number())
        if page_obj and page_obj.has_next()
        else ""
    )
    return {
        "page_obj": page_obj,
        "target_id": target_id,
        "prev_url": prev_url,
        "next_url": next_url,
    }

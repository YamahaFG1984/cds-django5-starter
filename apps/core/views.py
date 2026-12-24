"""Reusable HTMX view mixins and custom HTTP error handlers."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _

from apps.core.context import get_request_context
from apps.core.htmx import htmx_error_response, is_htmx_request


class HTMXTemplateMixin:
    """Serve partial_template_name for non-boosted HTMX requests and template_name otherwise."""

    partial_template_name: str | None = None

    def get_template_names(self) -> list[str]:
        htmx = getattr(self.request, "htmx", None)  # type: ignore[attr-defined]
        if htmx and not getattr(htmx, "boosted", False) and self.partial_template_name:
            return [self.partial_template_name]
        return super().get_template_names()  # type: ignore[misc]


def error_403(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """Render DaisyUI 403 page for full requests or safe toast for HTMX requests."""
    if is_htmx_request(request):
        return htmx_error_response(_("您没有执行该操作的权限"), status=403)
    return render(request, "errors/403.html", status=403)


def error_404(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """Render DaisyUI 404 page for full requests or safe toast for HTMX requests."""
    if is_htmx_request(request):
        return htmx_error_response(_("请求的资源不存在或已被删除"), status=404, level="warning")
    return render(request, "errors/404.html", status=404)


def error_500(request: HttpRequest) -> HttpResponse:
    """Render DaisyUI 500 page with request_id or safe toast for HTMX requests."""
    ctx = get_request_context()
    request_id = ctx.request_id if ctx else getattr(request, "request_id", "-")
    if is_htmx_request(request):
        return htmx_error_response(
            _("服务器内部错误（请求编号：%(rid)s）") % {"rid": request_id},
            status=500,
        )
    return render(request, "errors/500.html", {"request_id": request_id}, status=500)

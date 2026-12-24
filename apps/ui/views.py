"""Admin shell landing view and M2 HAT interaction endpoints."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.core.htmx import add_hx_trigger, toast_response
from apps.core.registry import dashboard_registry, menu_registry
from apps.core.views import HTMXTemplateMixin


class HomeView(LoginRequiredMixin, HTMXTemplateMixin, TemplateView):
    """Pluggable Dashboard rendering widgets discovered from DashboardWidgetRegistry."""

    template_name = "ui/home.html"
    partial_template_name = "ui/partials/home_content.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        widgets = dashboard_registry.get_for_user(self.request.user)
        rendered_widgets = []
        for widget in widgets:
            widget_ctx = {
                "widget": widget,
                "request": self.request,
                **widget.get_context(self.request.user),
            }
            rendered_widgets.append(
                {
                    "key": widget.key,
                    "title": str(widget.title),
                    "col_span": widget.col_span,
                    "html": render_to_string(
                        widget.template_name, widget_ctx, request=self.request
                    ),
                }
            )
        context["rendered_widgets"] = rendered_widgets
        context["registered_menu_count"] = len(menu_registry.all_items())
        context["registered_widget_count"] = len(rendered_widgets)
        return context


class ShellToastPreviewView(LoginRequiredMixin, View):
    """Trigger an HTMX HX-Trigger toast notification without swapping DOM."""

    def post(self, request: HttpRequest) -> HttpResponse:
        level = request.POST.get("level", "success")
        if level not in {"info", "success", "warning", "error"}:
            level = "info"
        response = HttpResponse(status=204)
        return toast_response(
            response,
            _("HAT 协议联动成功：这是由服务端 HX-Trigger 驱动的 Toast 通知"),
            level=level,
        )


class ShellModalPreviewView(LoginRequiredMixin, View):
    """Render a DaisyUI modal body fragment for HTMX modal lifecycle verification."""

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, "ui/partials/modal_preview.html")

    def post(self, request: HttpRequest) -> HttpResponse:
        response = HttpResponse(status=204)
        add_hx_trigger(response, "closeModal", True)
        return toast_response(
            response,
            _("弹窗操作已提交，服务端已下发 closeModal + showToast"),
            level="success",
        )

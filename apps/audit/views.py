"""Read-only AuditLog list, CSV export, and JSON diff detail views."""

import json

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views import View
from django.views.generic import TemplateView

from apps.audit.models import AuditLog
from apps.audit.selectors import (
    get_distinct_actions,
    get_distinct_target_models,
    list_audit_logs,
)
from apps.core.views import BaseListViewMixin, PermissionAccessMixin


class AuditLogListView(PermissionAccessMixin, BaseListViewMixin, TemplateView):
    """Searchable, filterable, read-only operational audit log viewer."""

    permission_required = "audit.view_auditlog"
    template_name = "audit/audit_list.html"
    partial_template_name = "audit/partials/audit_table.html"
    context_object_list_name = "logs"
    paginate_by = 20
    allowed_sort_fields = ("created_at", "action", "actor_username", "target_model")
    default_sort = "-created_at"
    export_filename = "audit_logs.csv"
    export_fields = (
        ("时间", "created_at"),
        ("操作人", "actor_username"),
        ("动作", "action"),
        ("目标模型", "target_model"),
        ("目标 ID", "target_id"),
        ("目标摘要", "target_repr"),
        ("IP", "ip_address"),
        ("链路 ID", "request_id"),
    )

    def get_base_queryset(self):
        return list_audit_logs(
            query=self.request.GET.get("q", "").strip(),
            action=self.request.GET.get("action", "").strip(),
            target_model=self.request.GET.get("target_model", "").strip(),
            date_from=self.request.GET.get("date_from", "").strip(),
            date_to=self.request.GET.get("date_to", "").strip(),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "q": self.request.GET.get("q", "").strip(),
                "selected_action": self.request.GET.get("action", "").strip(),
                "selected_model": self.request.GET.get("target_model", "").strip(),
                "date_from": self.request.GET.get("date_from", "").strip(),
                "date_to": self.request.GET.get("date_to", "").strip(),
                "action_choices": get_distinct_actions(),
                "model_choices": get_distinct_target_models(),
            }
        )
        return context


class AuditLogDetailView(PermissionAccessMixin, View):
    """HTMX modal showing structured before/after JSON diff and request trace metadata."""

    permission_required = "audit.view_auditlog"
    template_name = "audit/partials/audit_detail_modal.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        log = get_object_or_404(AuditLog.objects.select_related("actor"), pk=pk)
        diff_rows = []
        for field_name, delta in (log.changes or {}).items():
            if isinstance(delta, dict) and ("old" in delta or "new" in delta):
                diff_rows.append(
                    {
                        "field": field_name,
                        "old": _pretty(delta.get("old")),
                        "new": _pretty(delta.get("new")),
                    }
                )
            else:
                diff_rows.append({"field": field_name, "old": "-", "new": _pretty(delta)})

        return render(
            request,
            self.template_name,
            {
                "log": log,
                "diff_rows": diff_rows,
                "changes_json": json.dumps(log.changes or {}, ensure_ascii=False, indent=2),
            },
        )


def _pretty(val) -> str:
    if val is None:
        return "null"
    if isinstance(val, dict | list):
        return json.dumps(val, ensure_ascii=False)
    return str(val)

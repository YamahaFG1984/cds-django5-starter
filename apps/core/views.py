"""Reusable HTMX view mixins, CRUD list/modal base mixins, and custom error handlers."""

from collections.abc import Sequence
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.paginator import Paginator
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _

from apps.core.context import get_request_context
from apps.core.exports import ExportField, stream_csv_response
from apps.core.htmx import add_hx_trigger, htmx_error_response, is_htmx_request, toast_response


class PermissionAccessMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Require authentication (redirect/HX-Redirect) and Django permission (403)."""

    raise_exception = True

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            self.raise_exception = False
        return super().handle_no_permission()


class HTMXTemplateMixin:
    """Serve partial_template_name for non-boosted HTMX requests and template_name otherwise."""

    partial_template_name: str | None = None

    def get_template_names(self) -> list[str]:
        htmx = getattr(self.request, "htmx", None)  # type: ignore[attr-defined]
        if htmx and not getattr(htmx, "boosted", False) and self.partial_template_name:
            return [self.partial_template_name]
        return super().get_template_names()  # type: ignore[misc]


class BaseListViewMixin(HTMXTemplateMixin):
    """Composable list-view mixin providing whitelisted sorting, pagination, and CSV export.

    Subclasses implement `get_base_queryset()` and optionally declare:
    - `allowed_sort_fields`: mapping of query key -> ORM order field (or tuple of field names)
    - `default_sort`: default sort key (prefix '-' for descending)
    - `export_fields`: sequence of `(column_label, attr_or_callable)` enabling `?export=csv`
    - `export_filename`: downloaded CSV filename
    """

    paginate_by: int = 15
    allowed_sort_fields: dict[str, str] | Sequence[str] = ()
    default_sort: str = ""
    export_fields: Sequence[ExportField] = ()
    export_filename: str = "export.csv"
    context_object_list_name: str = "object_list"

    def get_base_queryset(self) -> QuerySet[Any]:
        raise NotImplementedError("Subclasses must implement get_base_queryset().")

    def _sort_map(self) -> dict[str, str]:
        if isinstance(self.allowed_sort_fields, dict):
            return dict(self.allowed_sort_fields)
        return {field: field for field in self.allowed_sort_fields}

    def get_active_sort(self) -> tuple[str, str]:
        """Return validated (sort_param, orm_order_by) using an explicit allowlist."""
        sort_map = self._sort_map()
        raw = (self.request.GET.get("sort") or "").strip()  # type: ignore[attr-defined]
        candidate = raw or self.default_sort
        if not candidate:
            return "", ""

        descending = candidate.startswith("-")
        field_key = candidate[1:] if descending else candidate
        if field_key not in sort_map:
            if not self.default_sort:
                return "", ""
            descending = self.default_sort.startswith("-")
            field_key = self.default_sort[1:] if descending else self.default_sort
            if field_key not in sort_map:
                return "", ""

        orm_field = sort_map[field_key]
        prefix = "-" if descending else ""
        return f"{prefix}{field_key}", f"{prefix}{orm_field}"

    def get_sorted_queryset(self) -> QuerySet[Any]:
        qs = self.get_base_queryset()
        _, order_by = self.get_active_sort()
        if order_by:
            qs = qs.order_by(order_by, "-pk")
        return qs

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.export_fields and request.GET.get("export") == "csv":
            return stream_csv_response(
                self.get_sorted_queryset(),
                self.export_fields,
                filename=self.export_filename,
            )
        return super().get(request, *args, **kwargs)  # type: ignore[misc]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)  # type: ignore[misc]
        qs = self.get_sorted_queryset()
        paginator = Paginator(qs, self.paginate_by)
        page_obj = paginator.get_page(self.request.GET.get("page", 1))  # type: ignore[attr-defined]
        active_sort, _ = self.get_active_sort()

        context["page_obj"] = page_obj
        context[self.context_object_list_name] = page_obj.object_list
        context["active_sort"] = active_sort
        context["can_export_csv"] = bool(self.export_fields)
        return context


class HTMXModalFormMixin:
    """Standardized HTMX modal form lifecycle (422 in-place errors, 204 close+refresh+toast)."""

    template_name: str = ""
    form_class: Any = None
    success_message: str = _("保存成功")
    refresh_table: bool = True

    def get_form_kwargs(self) -> dict[str, Any]:
        return {}

    def get_extra_context(self) -> dict[str, Any]:
        return {}

    def perform_save(self, form: Any) -> Any:
        raise NotImplementedError("Subclasses must implement perform_save(form).")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = self.form_class(**self.get_form_kwargs())
        return render(request, self.template_name, {"form": form, **self.get_extra_context()})

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = self.form_class(request.POST, request.FILES, **self.get_form_kwargs())
        if form.is_valid():
            try:
                self.perform_save(form)
            except ValueError as exc:
                form.add_error(None, str(exc))
            else:
                response = HttpResponse(status=204)
                add_hx_trigger(response, "closeModal", True)
                if self.refresh_table:
                    add_hx_trigger(response, "refreshTable", True)
                return toast_response(response, str(self.success_message), level="success")
        return render(
            request,
            self.template_name,
            {"form": form, **self.get_extra_context()},
            status=422,
        )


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

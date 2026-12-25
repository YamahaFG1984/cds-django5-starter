"""Unit tests for apps.core mixins, registries, contextvars, storage, and HTMX middleware."""

import json
import re
from types import SimpleNamespace

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse, HttpResponseRedirect
from django.test import RequestFactory, override_settings
from django.views.generic import TemplateView

from apps.core.context import RequestContextMiddleware, get_request_context
from apps.core.htmx import (
    HTMXErrorHandlingMiddleware,
    add_hx_trigger,
    htmx_error_response,
    htmx_redirect,
    toast_response,
)
from apps.core.models import PublicIDModel, SoftDeleteModel, TimeStampedModel, UUIDModel
from apps.core.registry import (
    DashboardWidget,
    DashboardWidgetRegistry,
    MenuItem,
    MenuRegistry,
)
from apps.core.storage import FileExtensionAndSizeValidator, hashed_upload_to
from apps.core.views import HTMXTemplateMixin


class _FakeUser:
    def __init__(self, *, authenticated: bool = True, perms: set[str] | None = None):
        self.is_authenticated = authenticated
        self._perms = perms or set()

    def has_perm(self, perm: str) -> bool:
        return perm in self._perms


def test_opt_in_model_mixins_are_abstract_and_define_expected_fields():
    assert TimeStampedModel._meta.abstract is True
    assert {"created_at", "updated_at"} <= {f.name for f in TimeStampedModel._meta.fields}

    assert UUIDModel._meta.abstract is True
    assert UUIDModel._meta.pk.name == "id"

    assert PublicIDModel._meta.abstract is True
    public_id_field = PublicIDModel._meta.get_field("public_id")
    assert public_id_field.unique is True
    assert public_id_field.db_index is True

    assert SoftDeleteModel._meta.abstract is True
    assert "deleted_at" in {f.name for f in SoftDeleteModel._meta.fields}


def test_menu_registry_filters_by_permission_sorts_and_marks_active():
    registry = MenuRegistry()
    registry.register(
        MenuItem(
            key="b.secret",
            group="admin",
            group_label="管理",
            group_order=20,
            label="受保护页面",
            url_name="healthz",
            permission="rbac.view_role",
            order=10,
            badge_callback=lambda user: 3,
        )
    )
    registry.register(
        MenuItem(
            key="a.home",
            group="workspace",
            group_label="工作台",
            group_order=10,
            label="系统概览",
            url_name="ui:home",
            permission=None,
            order=5,
        )
    )

    anon_groups = registry.get_grouped_for_user(_FakeUser(authenticated=False), current_path="/")
    assert len(anon_groups) == 1
    assert anon_groups[0].key == "workspace"
    assert anon_groups[0].items[0].is_active is True

    admin_groups = registry.get_grouped_for_user(
        _FakeUser(authenticated=True, perms={"rbac.view_role"}),
        current_path="/healthz",
    )
    assert [g.key for g in admin_groups] == ["workspace", "admin"]
    assert admin_groups[0].items[0].is_active is False
    assert admin_groups[1].items[0].is_active is True
    assert admin_groups[1].items[0].badge == 3

    registry.unregister("b.secret")
    assert len(registry.all_items()) == 1


def test_dashboard_widget_registry_permission_filtering_and_ordering():
    registry = DashboardWidgetRegistry()
    registry.register(
        DashboardWidget(
            key="w2",
            title="Second",
            template_name="t2.html",
            get_context=lambda u: {},
            permission="audit.view_auditlog",
            order=20,
        )
    )
    registry.register(
        DashboardWidget(
            key="w1",
            title="First",
            template_name="t1.html",
            get_context=lambda u: {},
            permission=None,
            order=10,
        )
    )

    assert [w.key for w in registry.get_for_user(_FakeUser(authenticated=False))] == ["w1"]
    assert [w.key for w in registry.get_for_user(_FakeUser(perms={"audit.view_auditlog"}))] == [
        "w1",
        "w2",
    ]


def test_request_context_middleware_echoes_request_id_and_cleans_up_on_exception():
    rf = RequestFactory()
    captured = {}

    def ok_view(request):
        ctx = get_request_context()
        assert ctx is not None
        captured["request_id"] = ctx.request_id
        captured["client_ip"] = ctx.client_ip
        captured["user_agent"] = ctx.user_agent
        return HttpResponse("ok")

    mw = RequestContextMiddleware(ok_view)
    with override_settings(TRUSTED_PROXY_COUNT=2):
        req = rf.get(
            "/",
            HTTP_X_REQUEST_ID="trace-12345",
            HTTP_X_FORWARDED_FOR="198.51.100.1, 203.0.113.10, 10.0.0.1",
            HTTP_USER_AGENT="pytest-agent",
        )
        resp = mw(req)

    assert resp["X-Request-ID"] == "trace-12345"
    assert captured == {
        "request_id": "trace-12345",
        "client_ip": "203.0.113.10",
        "user_agent": "pytest-agent",
    }
    assert get_request_context() is None

    # Single Nginx proxy (TRUSTED_PROXY_COUNT=1) defeats spoofed XFF via X-Real-IP / rightmost hop
    with override_settings(TRUSTED_PROXY_COUNT=1):
        mw(
            rf.get(
                "/",
                HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.55",
                HTTP_X_REAL_IP="203.0.113.55",
            )
        )
        assert captured["client_ip"] == "203.0.113.55"

        mw(rf.get("/", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.66"))
        assert captured["client_ip"] == "203.0.113.66"

    # Direct exposure (TRUSTED_PROXY_COUNT=0) ignores spoofed proxy headers completely
    with override_settings(TRUSTED_PROXY_COUNT=0):
        mw(
            rf.get(
                "/",
                REMOTE_ADDR="192.0.2.88",
                HTTP_X_FORWARDED_FOR="1.2.3.4",
                HTTP_X_REAL_IP="1.2.3.4",
            )
        )
        assert captured["client_ip"] == "192.0.2.88"

    # Malicious header should be replaced with generated UUID hex
    bad_req = rf.get("/", HTTP_X_REQUEST_ID="bad header\r\nX-Inject: 1")
    bad_resp = mw(bad_req)
    assert re.fullmatch(r"[0-9a-f]{32}", bad_resp["X-Request-ID"])

    # Context MUST reset even when view raises an unhandled exception
    def boom_view(request):
        assert get_request_context() is not None
        raise RuntimeError("boom")

    boom_mw = RequestContextMiddleware(boom_view)
    with pytest.raises(RuntimeError, match="boom"):
        boom_mw(rf.get("/"))
    assert get_request_context() is None


def test_storage_validator_and_hashed_upload_to():
    validator = FileExtensionAndSizeValidator(
        allowed_extensions=(".png", ".jpg"),
        max_size_bytes=10,
    )
    validator(SimpleUploadedFile("avatar.png", b"12345"))

    with pytest.raises(ValidationError) as exc_ext:
        validator(SimpleUploadedFile("shell.php", b"123"))
    assert exc_ext.value.code == "invalid_extension"

    with pytest.raises(ValidationError) as exc_size:
        validator(SimpleUploadedFile("big.png", b"01234567890"))
    assert exc_size.value.code == "file_too_large"

    upload_to = hashed_upload_to("avatars")
    path = upload_to(None, "../../evil/中文头像.PNG")
    assert re.fullmatch(r"avatars/\d{4}/\d{2}/[0-9a-f]{32}\.png", path)

    with pytest.raises(ValueError, match="Invalid upload prefix"):
        hashed_upload_to("../escape")


def test_htmx_helpers_and_template_mixin():
    resp = HttpResponse(status=204)
    add_hx_trigger(resp, "closeModal", True)
    toast_response(resp, "保存成功", level="success")
    payload = json.loads(resp["HX-Trigger"])
    assert payload == {
        "closeModal": True,
        "showToast": {"level": "success", "message": "保存成功"},
    }

    redir = htmx_redirect("/accounts/login/")
    assert redir.status_code == 204
    assert redir["HX-Redirect"] == "/accounts/login/"

    err = htmx_error_response("无权限", status=403)
    assert err.status_code == 403
    assert err["HX-Reswap"] == "none"

    class DummyView(HTMXTemplateMixin, TemplateView):
        template_name = "full.html"
        partial_template_name = "partial.html"

    view = DummyView()
    view.request = SimpleNamespace(htmx=SimpleNamespace(__bool__=lambda s: True, boosted=False))
    assert view.get_template_names() == ["partial.html"]

    view.request = SimpleNamespace(htmx=SimpleNamespace(__bool__=lambda s: True, boosted=True))
    assert view.get_template_names() == ["full.html"]


def test_htmx_error_handling_middleware_for_401_403_and_500():
    rf = RequestFactory()

    # 1. Login redirect on HTMX -> 204 + HX-Redirect
    login_mw = HTMXErrorHandlingMiddleware(
        lambda req: HttpResponseRedirect("/accounts/login/?next=/users/")
    )
    htmx_req = rf.get("/users/", HTTP_HX_REQUEST="true")
    resp = login_mw(htmx_req)
    assert resp.status_code == 204
    assert resp["HX-Redirect"] == "/accounts/login/?next=/users/"

    # 2. PermissionDenied on HTMX -> 403 + HX-Reswap: none + showToast
    perm_resp = login_mw.process_exception(htmx_req, PermissionDenied("禁止删除内置角色"))
    assert perm_resp is not None
    assert perm_resp.status_code == 403
    assert perm_resp["HX-Reswap"] == "none"
    assert json.loads(perm_resp["HX-Trigger"])["showToast"]["message"] == "禁止删除内置角色"

    # 3. Unhandled 500 in prod on HTMX -> 500 + HX-Reswap: none + request_id in toast
    htmx_req.request_id = "req-abc-999"
    with override_settings(DEBUG=False):
        err_resp = login_mw.process_exception(htmx_req, ValueError("internal crash"))
    assert err_resp is not None
    assert err_resp.status_code == 500
    assert err_resp["HX-Reswap"] == "none"
    toast = json.loads(err_resp["HX-Trigger"])["showToast"]
    assert toast["level"] == "error"
    assert "req-abc-999" in toast["message"]
    assert "internal crash" not in toast["message"]

"""Tests for M5 safe streaming CSV export, BaseListViewMixin, and HTMXModalFormMixin."""

import datetime
import json
from types import SimpleNamespace

import pytest
from django import forms
from django.http import StreamingHttpResponse
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.accounts.tests.factories import UserFactory
from apps.core.exports import (
    build_content_disposition,
    sanitize_csv_cell,
    stream_csv_response,
)
from apps.core.views import HTMXModalFormMixin
from apps.rbac.tests.factories import RoleFactory


def test_sanitize_csv_cell_neutralizes_formula_injection_and_formats_types():
    for payload in (
        "=CMD|' /C calc'!A0",
        "+1+1",
        "-2+3",
        "@SUM(1+1)",
        "\t=HYPERLINK()",
        "\r+cmd",
        "   =evil()",
    ):
        sanitized = sanitize_csv_cell(payload)
        assert sanitized.startswith("'"), f"Failed to neutralize {payload!r}"

    assert sanitize_csv_cell(None) == ""
    assert sanitize_csv_cell(True) == "是"
    assert sanitize_csv_cell(False) == "否"
    assert sanitize_csv_cell("普通中文名称") == "普通中文名称"

    utc_dt = datetime.datetime(2026, 6, 1, 0, 30, 0, tzinfo=datetime.UTC)
    assert sanitize_csv_cell(utc_dt) == timezone.localtime(utc_dt).strftime("%Y-%m-%d %H:%M:%S")
    assert sanitize_csv_cell(datetime.date(2026, 6, 1)) == "2026-06-01"


def test_build_content_disposition_prevents_header_injection():
    header = build_content_disposition('users\r\nX-Evil: 1".csv')
    assert "\r" not in header
    assert "\n" not in header
    assert 'filename="' in header
    assert "filename*=UTF-8''" in header


def test_stream_csv_response_emits_utf8_bom_and_extracts_nested_and_callable_fields():
    rows = [
        SimpleNamespace(
            name="=EVIL()",
            meta=SimpleNamespace(owner="alice"),
            tags=["a", "b"],
        )
    ]
    resp = stream_csv_response(
        rows,
        fields=[
            ("名称", "name"),
            ("负责人", "meta.owner"),
            ("标签", lambda o: "|".join(o.tags)),
        ],
        filename="report.csv",
    )
    assert isinstance(resp, StreamingHttpResponse)
    assert resp["X-Content-Type-Options"] == "nosniff"
    body = b"".join(resp.streaming_content).decode("utf-8")
    assert body.startswith("\ufeff名称,负责人,标签")
    assert "'=EVIL(),alice,a|b" in body


@pytest.mark.django_db
def test_rbac_user_list_whitelisted_sort_and_filtered_csv_export(client):
    admin = UserFactory(username="exp_admin", is_superuser=True)
    UserFactory(username="alpha_user", display_name="=cmd|' /C calc'!A0", email="a@example.com")
    UserFactory(username="zeta_user", display_name="普通用户", email="z@example.com")
    client.force_login(admin)

    # Valid sort ascending & descending
    asc = client.get(
        f"{reverse('rbac:user_list')}?sort=username", HTTP_HX_REQUEST="true"
    ).content.decode()
    assert asc.index("alpha_user") < asc.index("zeta_user")

    desc = client.get(
        f"{reverse('rbac:user_list')}?sort=-username", HTTP_HX_REQUEST="true"
    ).content.decode()
    assert desc.index("zeta_user") < desc.index("alpha_user")

    # Malicious non-whitelisted sort falls back cleanly without 500
    bad_sort = client.get(f"{reverse('rbac:user_list')}?sort=password", HTTP_HX_REQUEST="true")
    assert bad_sort.status_code == 200

    # Filtered streaming CSV export neutralizes formula injection and respects ?q=
    csv_resp = client.get(f"{reverse('rbac:user_list')}?q=alpha_user&export=csv")
    assert isinstance(csv_resp, StreamingHttpResponse)
    assert csv_resp.status_code == 200
    csv_text = b"".join(csv_resp.streaming_content).decode("utf-8")
    assert csv_text.startswith("\ufeff用户名,显示名称")
    assert "alpha_user" in csv_text
    assert "'=cmd|" in csv_text
    assert "zeta_user" not in csv_text


@pytest.mark.django_db
def test_rbac_role_csv_export_respects_permission_and_filters(client):
    normal = UserFactory(username="no_perm_user")
    client.force_login(normal)
    assert client.get(f"{reverse('rbac:role_list')}?export=csv").status_code == 403

    admin = UserFactory(username="role_exp_admin", is_superuser=True)
    RoleFactory(code="ops-team", name="运维组")
    RoleFactory(code="fin-team", name="财务组")
    client.force_login(admin)

    resp = client.get(f"{reverse('rbac:role_list')}?q=ops-team&export=csv")
    assert isinstance(resp, StreamingHttpResponse)
    csv_text = b"".join(resp.streaming_content).decode("utf-8")
    assert "ops-team" in csv_text
    assert "fin-team" not in csv_text


def test_htmx_modal_form_mixin_returns_422_on_error_and_204_on_success():
    class SampleForm(forms.Form):
        title = forms.CharField(min_length=3)

    saved = []

    class SampleModalView(HTMXModalFormMixin, View):
        template_name = "ui/partials/modal_preview.html"
        form_class = SampleForm
        success_message = "提交成功"

        def perform_save(self, form):
            if form.cleaned_data["title"] == "conflict":
                raise ValueError("名称冲突")
            saved.append(form.cleaned_data["title"])

    rf = RequestFactory()
    view = SampleModalView.as_view()

    # Invalid form -> 422
    r_invalid = view(rf.post("/", {"title": "a"}))
    assert r_invalid.status_code == 422

    # Domain ValueError -> 422
    r_conflict = view(rf.post("/", {"title": "conflict"}))
    assert r_conflict.status_code == 422

    # Valid form -> 204 + closeModal + refreshTable + showToast
    r_ok = view(rf.post("/", {"title": "valid-title"}))
    assert r_ok.status_code == 204
    assert saved == ["valid-title"]
    trigger = json.loads(r_ok["HX-Trigger"])
    assert trigger["closeModal"] is True
    assert trigger["refreshTable"] is True
    assert trigger["showToast"]["message"] == "提交成功"

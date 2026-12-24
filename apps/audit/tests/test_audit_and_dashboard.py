"""Tests for M7 explicit AuditLog, secret redaction, immutability, and pluggable Dashboard."""

import datetime
import decimal
import uuid

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.http import StreamingHttpResponse
from django.test import RequestFactory
from django.urls import reverse

from apps.accounts.tests.factories import UserFactory
from apps.audit.admin import AuditLogAdmin
from apps.audit.models import AuditLog
from apps.audit.services import AUDIT_REDACTED, build_changes_diff, record_audit
from apps.core.context import RequestContextData, reset_request_context, set_request_context
from apps.rbac.services import create_role, reset_managed_user_password, update_role
from apps.rbac.tests.factories import RoleFactory
from apps.sysconfig.services import create_system_setting, update_system_setting


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_build_changes_diff_redacts_sensitive_keys_and_handles_complex_types():
    diff = build_changes_diff(
        {
            "name": "old",
            "api_token": "tok_old_123",
            "raw_value": "secret_v1",
            "unchanged": 1,
        },
        {
            "name": "new",
            "api_token": "tok_new_456",
            "raw_value": "secret_v2",
            "unchanged": 1,
            "uid": uuid.UUID("11111111-1111-1111-1111-111111111111"),
            "amount": decimal.Decimal("99.50"),
            "day": datetime.date(2026, 12, 24),
        },
        redact_fields={"raw_value"},
    )
    assert "unchanged" not in diff
    assert diff["name"] == {"old": "old", "new": "new"}
    assert diff["api_token"] == {"old": AUDIT_REDACTED, "new": AUDIT_REDACTED}
    assert diff["raw_value"] == {"old": AUDIT_REDACTED, "new": AUDIT_REDACTED}
    assert diff["uid"]["new"] == "11111111-1111-1111-1111-111111111111"
    assert diff["amount"]["new"] == "99.50"
    assert diff["day"]["new"] == "2026-12-24"


@pytest.mark.django_db
def test_record_audit_reads_contextvars_and_preserves_actor_snapshot_after_user_deletion():
    actor = UserFactory(username="ephemeral_admin")
    token = set_request_context(
        RequestContextData(
            request_id="rid-audit-777",
            client_ip="203.0.113.55",
            user_agent="AuditTestBrowser/1.0",
        )
    )
    try:
        log = record_audit(
            actor=actor,
            action="demo.custom_action",
            target=actor,
            changes={"status": {"old": "draft", "new": "published"}},
        )
    finally:
        reset_request_context(token)

    actor.delete()
    log.refresh_from_db()
    assert log.actor is None
    assert log.actor_username == "ephemeral_admin"
    assert log.ip_address == "203.0.113.55"
    assert log.request_id == "rid-audit-777"
    assert log.user_agent == "AuditTestBrowser/1.0"


@pytest.mark.django_db
def test_rbac_and_sysconfig_services_record_explicit_audits_with_secret_redaction(
    django_capture_on_commit_callbacks,
):
    admin = UserFactory(username="audit_super", is_superuser=True)
    member = UserFactory(username="target_member")

    # 1. RBAC role create + update + password reset
    with django_capture_on_commit_callbacks(execute=True):
        role = create_role(actor=admin, code="ops_audit", name="审计测试角色")
        update_role(actor=admin, role=role, name="审计测试角色V2", is_active=True)
        reset_managed_user_password(actor=admin, target_user=member, new_password="SecretNew#2026")

    role_update_log = AuditLog.objects.get(action="role.update", target_id=str(role.pk))
    assert role_update_log.changes["name"] == {"old": "审计测试角色", "new": "审计测试角色V2"}

    pwd_log = AuditLog.objects.get(action="user.reset_password", target_id=str(member.pk))
    assert "SecretNew#2026" not in str(pwd_log.changes)
    assert pwd_log.changes["password"]["new"] == AUDIT_REDACTED

    # 2. Secret SystemSetting create + update NEVER leaks plaintext into AuditLog
    with django_capture_on_commit_callbacks(execute=True):
        sec = create_system_setting(
            actor=admin,
            key="payment.secret_key",
            value_type="str",
            raw_value="live_secret_v1_xyz",
            is_secret=True,
        )
        update_system_setting(
            actor=admin,
            setting_obj=sec,
            value_type="str",
            raw_value="live_secret_v2_abc",
            is_secret=True,
            description="轮换密钥",
        )

    sec_logs = list(
        AuditLog.objects.filter(
            target_model="sysconfig.systemsetting",
            target_id=str(sec.pk),
        )
    )
    assert len(sec_logs) == 2
    for entry in sec_logs:
        blob = str(entry.changes)
        assert "live_secret_v1_xyz" not in blob
        assert "live_secret_v2_abc" not in blob


@pytest.mark.django_db
def test_audit_log_views_immutability_csv_export_and_n_plus_one(
    client,
    django_assert_max_num_queries,
):
    normal = UserFactory(username="no_audit_perm")
    client.force_login(normal)
    assert client.get(reverse("audit:log_list")).status_code == 403

    admin = UserFactory(username="audit_viewer", is_superuser=True)
    for i in range(6):
        record_audit(
            actor=admin,
            action="role.update" if i % 2 == 0 else "setting.update",
            target_model="rbac.role",
            target_id=str(i),
            target_repr=f"角色#{i}",
            changes={"name": {"old": f"old-{i}", "new": f"new-{i}"}},
        )

    client.force_login(admin)

    # N+1 guard on audit list partial
    with django_assert_max_num_queries(6):
        list_resp = client.get(reverse("audit:log_list"), HTTP_HX_REQUEST="true")
    assert list_resp.status_code == 200
    assert "audit_viewer" in list_resp.content.decode()

    # Filter & CSV export
    csv_resp = client.get(f"{reverse('audit:log_list')}?action=role.update&export=csv")
    assert isinstance(csv_resp, StreamingHttpResponse)
    csv_text = b"".join(csv_resp.streaming_content).decode("utf-8")
    assert "role.update" in csv_text
    assert "setting.update" not in csv_text

    # Detail modal renders JSON Diff table
    first_log = AuditLog.objects.first()
    detail_resp = client.get(
        reverse("audit:log_detail", args=[first_log.pk]),
        HTTP_HX_REQUEST="true",
    )
    assert detail_resp.status_code == 200
    assert "变更前 (Old)" in detail_resp.content.decode()

    # Django Admin strictly read-only
    admin_obj = AuditLogAdmin(AuditLog, AdminSite())
    req = RequestFactory().get("/")
    req.user = admin
    assert admin_obj.has_add_permission(req) is False
    assert admin_obj.has_change_permission(req, first_log) is False
    assert admin_obj.has_delete_permission(req, first_log) is False


@pytest.mark.django_db
def test_pluggable_dashboard_filters_widgets_by_permission(client):
    # 1. Plain user with zero admin permissions sees fallback welcome & zero widgets
    plain = UserFactory(username="plain_dash_user")
    client.force_login(plain)
    plain_html = client.get(reverse("ui:home")).content.decode()
    assert "欢迎使用 CDS 管理控制台" in plain_html
    assert "账号与角色概览" not in plain_html
    assert "近期操作审计" not in plain_html

    # 2. User with ONLY accounts.view_user sees ONLY RBAC widget
    perm_user = UserFactory(username="rbac_dash_user")
    role = RoleFactory(code="dash-viewer", name="工作台用户查看")
    role.permissions.add(
        Permission.objects.get(content_type__app_label="accounts", codename="view_user")
    )
    role.users.add(perm_user)
    client.force_login(perm_user)
    perm_html = client.get(reverse("ui:home")).content.decode()
    assert "账号与角色概览" in perm_html
    assert "近期操作审计" not in perm_html
    assert "字典与配置中心" not in perm_html

    # 3. Superuser sees all 3 auto-discovered platform widgets
    super_user = UserFactory(username="super_dash_user", is_superuser=True)
    client.force_login(super_user)
    super_html = client.get(reverse("ui:home")).content.decode()
    assert "账号与角色概览" in super_html
    assert "字典与配置中心" in super_html
    assert "近期操作审计" in super_html

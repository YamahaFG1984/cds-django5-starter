"""Comprehensive tests for M4 RBAC permissions, cache eviction, menus, N+1, and HTMX CRUD."""

import json

import pytest
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.rbac.cache import user_perms_cache_key
from apps.rbac.models import Role
from apps.rbac.services import (
    RBACDomainError,
    delete_role,
    toggle_user_active,
    update_managed_user,
    update_role,
)
from apps.rbac.tests.factories import RoleFactory


def _perm(app_label: str, codename: str) -> Permission:
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.django_db
def test_rbac_permission_grant_cache_eviction_and_dynamic_menu(
    client,
    django_capture_on_commit_callbacks,
):
    admin = UserFactory(username="superadmin", is_superuser=True)
    staff = UserFactory(username="operator")
    view_user_perm = _perm("accounts", "view_user")

    role = RoleFactory(code="viewer", name="查看员")
    role.permissions.add(view_user_perm)
    role.users.add(staff)

    # 1. Granted permission populates cache & shows dynamic menu item
    fresh_staff = User.objects.get(pk=staff.pk)
    assert fresh_staff.has_perm("accounts.view_user") is True
    assert cache.get(user_perms_cache_key(staff.pk)) == ["accounts.view_user"]

    client.force_login(staff)
    home_html = client.get(reverse("ui:home")).content.decode()
    assert "用户管理" in home_html
    assert "角色管理" not in home_html
    assert client.get(reverse("rbac:user_list")).status_code == 200

    # 2. Revoking permission via service evicts cache on commit -> immediate loss of access
    with django_capture_on_commit_callbacks(execute=True):
        update_role(actor=admin, role=role, name=role.name, is_active=True, permission_ids=[])

    assert cache.get(user_perms_cache_key(staff.pk)) is None
    reloaded = User.objects.get(pk=staff.pk)
    assert reloaded.has_perm("accounts.view_user") is False

    # Menu item hidden & direct access returns 403 (page for browser, toast for HTMX)
    assert "用户管理" not in client.get(reverse("ui:home")).content.decode()
    browser_403 = client.get(reverse("rbac:user_list"))
    assert browser_403.status_code == 403
    assert "没有权限访问该资源" in browser_403.content.decode()

    htmx_403 = client.get(reverse("rbac:user_list"), HTTP_HX_REQUEST="true")
    assert htmx_403.status_code == 403
    assert htmx_403["HX-Reswap"] == "none"
    assert json.loads(htmx_403["HX-Trigger"])["showToast"]["level"] == "error"


@pytest.mark.django_db
def test_deactivating_role_revokes_effective_permissions(django_capture_on_commit_callbacks):
    admin = UserFactory(is_superuser=True)
    member = UserFactory()
    role = RoleFactory(code="auditor", name="审计员")
    role.permissions.add(_perm("rbac", "view_role"))
    role.users.add(member)

    assert User.objects.get(pk=member.pk).has_perm("rbac.view_role") is True

    with django_capture_on_commit_callbacks(execute=True):
        update_role(actor=admin, role=role, name=role.name, is_active=False)

    assert User.objects.get(pk=member.pk).has_perm("rbac.view_role") is False


@pytest.mark.django_db
def test_superuser_self_lockout_last_superuser_and_builtin_role_guards():
    only_super = UserFactory(username="root", is_superuser=True, is_active=True)
    second_admin = UserFactory(username="helper", is_superuser=False, is_active=True)

    # Cannot deactivate self
    with pytest.raises(RBACDomainError, match="不能停用当前登录账号"):
        toggle_user_active(actor=only_super, target_user=only_super)

    # Another user cannot deactivate the last active superuser
    with pytest.raises(RBACDomainError, match="至少需要保留一名启用状态的超级管理员"):
        update_managed_user(
            actor=second_admin,
            target_user=only_super,
            display_name=only_super.display_name,
            email=only_super.email,
            is_active=False,
        )

    # Builtin role cannot be deleted or deactivated
    builtin = RoleFactory(code="sys-admin", name="系统内置", is_builtin=True)
    with pytest.raises(RBACDomainError, match="不允许停用"):
        update_role(actor=only_super, role=builtin, name=builtin.name, is_active=False)
    with pytest.raises(RBACDomainError, match="不允许删除"):
        delete_role(actor=only_super, role=builtin)


@pytest.mark.django_db
def test_user_and_role_htmx_crud_flows(client, django_capture_on_commit_callbacks):
    admin = UserFactory(username="crud_admin", is_superuser=True)
    client.force_login(admin)

    # 1. Create role via HTMX modal
    view_user_perm = _perm("accounts", "view_user")
    create_role_resp = client.post(
        reverse("rbac:role_create"),
        {
            "code": "support",
            "name": "客服专员",
            "description": "只读用户列表",
            "is_active": "on",
            "permissions": [str(view_user_perm.pk)],
        },
        HTTP_HX_REQUEST="true",
    )
    assert create_role_resp.status_code == 204
    trigger = json.loads(create_role_resp["HX-Trigger"])
    assert trigger["closeModal"] is True
    assert trigger["refreshTable"] is True
    role = Role.objects.get(code="support")
    assert role.permissions.count() == 1

    # 2. Create user with role via HTMX modal
    create_user_resp = client.post(
        reverse("rbac:user_create"),
        {
            "username": "newstaff",
            "display_name": "新员工",
            "email": "newstaff@example.com",
            "phone": "13600136000",
            "password": "ComplexPassword#2026",
            "is_active": "on",
            "roles": [str(role.pk)],
        },
        HTTP_HX_REQUEST="true",
    )
    assert create_user_resp.status_code == 204
    new_user = User.objects.get(username="newstaff")
    assert new_user.has_perm("accounts.view_user") is True

    # 3. Search user partial table
    partial = client.get(
        f"{reverse('rbac:user_list')}?q=newstaff",
        HTTP_HX_REQUEST="true",
    )
    assert partial.status_code == 200
    assert "<!doctype html>" not in partial.content.decode().lower()
    assert "新员工" in partial.content.decode()

    # 4. Toggle user active & reset password
    with django_capture_on_commit_callbacks(execute=True):
        toggle_resp = client.post(
            reverse("rbac:user_toggle_active", args=[new_user.pk]),
            HTTP_HX_REQUEST="true",
        )
    assert toggle_resp.status_code == 204
    new_user.refresh_from_db()
    assert new_user.is_active is False

    reset_resp = client.post(
        reverse("rbac:user_reset_password", args=[new_user.pk]),
        {
            "new_password1": "ResetStrong#2026",
            "new_password2": "ResetStrong#2026",
        },
        HTTP_HX_REQUEST="true",
    )
    assert reset_resp.status_code == 204
    new_user.refresh_from_db()
    assert new_user.check_password("ResetStrong#2026")

    # 5. Delete non-builtin role
    with django_capture_on_commit_callbacks(execute=True):
        del_resp = client.post(
            reverse("rbac:role_delete", args=[role.pk]),
            HTTP_HX_REQUEST="true",
        )
    assert del_resp.status_code == 204
    assert not Role.objects.filter(pk=role.pk).exists()


@pytest.mark.django_db
def test_user_and_role_lists_avoid_n_plus_one_queries(client, django_assert_max_num_queries):
    admin = UserFactory(is_superuser=True)
    roles = [RoleFactory() for _ in range(5)]
    for i in range(10):
        u = UserFactory()
        u.rbac_roles.add(roles[i % len(roles)])

    client.force_login(admin)

    # Constant query count regardless of 10 users / 5 roles (prefetch_related + Count annotate)
    with django_assert_max_num_queries(7):
        resp_users = client.get(reverse("rbac:user_list"), HTTP_HX_REQUEST="true")
    assert resp_users.status_code == 200

    with django_assert_max_num_queries(5):
        resp_roles = client.get(reverse("rbac:role_list"), HTTP_HX_REQUEST="true")
    assert resp_roles.status_code == 200


@pytest.mark.django_db
def test_user_and_role_edit_modals_and_filters(client, django_capture_on_commit_callbacks):
    admin = UserFactory(username="editor_admin", is_superuser=True)
    target = UserFactory(username="member1", email="m1@example.com", is_active=True)
    role = RoleFactory(code="ops", name="运维")
    client.force_login(admin)

    # Role create/edit GET & POST
    assert client.get(reverse("rbac:role_create"), HTTP_HX_REQUEST="true").status_code == 200
    assert (
        client.get(reverse("rbac:role_edit", args=[role.pk]), HTTP_HX_REQUEST="true").status_code
        == 200
    )
    with django_capture_on_commit_callbacks(execute=True):
        edit_role = client.post(
            reverse("rbac:role_edit", args=[role.pk]),
            {"name": "系统运维", "description": "已更新", "is_active": "on"},
            HTTP_HX_REQUEST="true",
        )
    assert edit_role.status_code == 204
    role.refresh_from_db()
    assert role.name == "系统运维"

    # User edit GET & POST assigning role
    assert (
        client.get(reverse("rbac:user_edit", args=[target.pk]), HTTP_HX_REQUEST="true").status_code
        == 200
    )
    with django_capture_on_commit_callbacks(execute=True):
        edit_user = client.post(
            reverse("rbac:user_edit", args=[target.pk]),
            {
                "display_name": "成员一号",
                "email": "m1@example.com",
                "phone": "13500135000",
                "is_active": "on",
                "roles": [str(role.pk)],
            },
            HTTP_HX_REQUEST="true",
        )
    assert edit_user.status_code == 204
    target.refresh_from_db()
    assert target.display_name == "成员一号"
    assert list(target.rbac_roles.values_list("pk", flat=True)) == [role.pk]

    # Filter branches (status + role + query)
    filtered_users = client.get(
        f"{reverse('rbac:user_list')}?status=active&role={role.pk}",
        HTTP_HX_REQUEST="true",
    )
    assert "成员一号" in filtered_users.content.decode()
    filtered_roles = client.get(
        f"{reverse('rbac:role_list')}?q=系统运维&status=active",
        HTTP_HX_REQUEST="true",
    )
    assert "系统运维" in filtered_roles.content.decode()

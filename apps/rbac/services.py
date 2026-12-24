"""Pure write services for RBAC roles & managed users (zero HttpRequest — ADR-007)."""

from collections.abc import Iterable

from django.db import transaction
from django.utils.translation import gettext as _

from apps.accounts.models import User
from apps.audit.services import AUDIT_REDACTED, build_changes_diff, record_audit
from apps.rbac.cache import invalidate_user_permissions
from apps.rbac.models import Role


class RBACDomainError(ValueError):
    """Raised when an RBAC operation violates a domain safety invariant."""


def _ensure_not_self_or_last_superuser_deactivation(*, actor: User, target_user: User) -> None:
    if target_user.pk == actor.pk:
        raise RBACDomainError(_("不能停用当前登录账号，防止自我锁死"))
    if target_user.is_superuser:
        other_active_superusers = (
            User.objects.filter(is_superuser=True, is_active=True)
            .exclude(pk=target_user.pk)
            .exists()
        )
        if not other_active_superusers:
            raise RBACDomainError(_("系统至少需要保留一名启用状态的超级管理员"))


@transaction.atomic
def create_role(
    *,
    actor: User,
    code: str,
    name: str,
    description: str = "",
    is_active: bool = True,
    is_builtin: bool = False,
    permission_ids: Iterable[int] | None = None,
) -> Role:
    """Create a new RBAC role and assign its initial permission set."""
    role = Role(
        code=code.strip().lower(),
        name=name.strip(),
        description=description.strip(),
        is_active=is_active,
        is_builtin=is_builtin,
    )
    role.full_clean()
    role.save()
    if permission_ids is not None:
        role.permissions.set(list(permission_ids))

    perm_codes = sorted(role.permissions.values_list("codename", flat=True))
    record_audit(
        actor=actor,
        action="role.create",
        target=role,
        changes=build_changes_diff(
            {},
            {
                "code": role.code,
                "name": role.name,
                "is_active": role.is_active,
                "permissions": perm_codes,
            },
        ),
    )
    return role


@transaction.atomic
def update_role(
    *,
    actor: User,
    role: Role,
    name: str,
    description: str = "",
    is_active: bool = True,
    permission_ids: Iterable[int] | None = None,
) -> Role:
    """Update role attributes/permissions and evict affected users' cache on commit."""
    if role.is_builtin and not is_active:
        raise RBACDomainError(_("系统内置角色不允许停用"))

    before_perms = sorted(role.permissions.values_list("codename", flat=True))
    before = {
        "name": role.name,
        "description": role.description,
        "is_active": role.is_active,
        "permissions": before_perms,
    }

    role.name = name.strip()
    role.description = description.strip()
    role.is_active = is_active
    role.full_clean()
    role.save(update_fields=["name", "description", "is_active", "updated_at"])

    if permission_ids is not None:
        role.permissions.set(list(permission_ids))

    after_perms = sorted(role.permissions.values_list("codename", flat=True))
    after = {
        "name": role.name,
        "description": role.description,
        "is_active": role.is_active,
        "permissions": after_perms,
    }

    affected_user_ids = list(role.users.values_list("id", flat=True))
    transaction.on_commit(lambda: invalidate_user_permissions(affected_user_ids))
    record_audit(
        actor=actor,
        action="role.update",
        target=role,
        changes=build_changes_diff(before, after),
    )
    return role


@transaction.atomic
def delete_role(*, actor: User, role: Role) -> None:
    """Delete a non-builtin role and invalidate affected users' cached permissions on commit."""
    if role.is_builtin:
        raise RBACDomainError(_("系统内置角色不允许删除"))

    role_id = str(role.pk)
    role_repr = str(role)
    snapshot = {"code": role.code, "name": role.name, "is_active": role.is_active}
    affected_user_ids = list(role.users.values_list("id", flat=True))
    role.delete()
    transaction.on_commit(lambda: invalidate_user_permissions(affected_user_ids))
    record_audit(
        actor=actor,
        action="role.delete",
        target_model="rbac.role",
        target_id=role_id,
        target_repr=role_repr,
        changes=build_changes_diff(snapshot, {}),
    )


@transaction.atomic
def create_managed_user(
    *,
    actor: User,
    username: str,
    email: str,
    password: str,
    display_name: str = "",
    phone: str = "",
    is_active: bool = True,
    is_superuser: bool = False,
    role_ids: Iterable[int] | None = None,
) -> User:
    """Create a managed user account and assign initial RBAC roles."""
    user = User.objects.create_user(
        username=username.strip(),
        email=email,
        password=password,
        display_name=display_name.strip(),
        phone=phone.strip(),
        is_active=is_active,
        is_superuser=is_superuser,
        is_staff=is_superuser,
    )
    if role_ids is not None:
        user.rbac_roles.set(list(role_ids))

    role_codes = sorted(user.rbac_roles.values_list("code", flat=True))
    record_audit(
        actor=actor,
        action="user.create",
        target=user,
        changes=build_changes_diff(
            {},
            {
                "username": user.username,
                "email": user.email,
                "display_name": user.display_name,
                "is_active": user.is_active,
                "roles": role_codes,
            },
        ),
    )
    return user


@transaction.atomic
def update_managed_user(
    *,
    actor: User,
    target_user: User,
    display_name: str,
    email: str,
    phone: str = "",
    is_active: bool = True,
    role_ids: Iterable[int] | None = None,
) -> User:
    """Update a user's profile, status, and RBAC roles with safety guards and cache eviction."""
    if not is_active and target_user.is_active:
        _ensure_not_self_or_last_superuser_deactivation(actor=actor, target_user=target_user)

    before_roles = sorted(target_user.rbac_roles.values_list("code", flat=True))
    before = {
        "display_name": target_user.display_name,
        "email": target_user.email,
        "phone": target_user.phone,
        "is_active": target_user.is_active,
        "roles": before_roles,
    }

    target_user.display_name = display_name.strip()
    target_user.email = User.objects.normalize_email(email)
    clean_phone = phone.strip()
    if clean_phone != target_user.phone:
        target_user.phone = clean_phone
        target_user.phone_verified_at = None
    target_user.is_active = is_active
    target_user.full_clean()
    target_user.save()

    if role_ids is not None:
        target_user.rbac_roles.set(list(role_ids))

    after_roles = sorted(target_user.rbac_roles.values_list("code", flat=True))
    after = {
        "display_name": target_user.display_name,
        "email": target_user.email,
        "phone": target_user.phone,
        "is_active": target_user.is_active,
        "roles": after_roles,
    }

    uid = target_user.pk
    transaction.on_commit(lambda: invalidate_user_permissions([uid]))
    record_audit(
        actor=actor,
        action="user.update",
        target=target_user,
        changes=build_changes_diff(before, after),
    )
    return target_user


@transaction.atomic
def toggle_user_active(*, actor: User, target_user: User) -> User:
    """Toggle a managed user's active status while protecting self & last superuser."""
    old_state = target_user.is_active
    next_state = not old_state
    if not next_state:
        _ensure_not_self_or_last_superuser_deactivation(actor=actor, target_user=target_user)

    target_user.is_active = next_state
    target_user.save(update_fields=["is_active", "updated_at"])
    uid = target_user.pk
    transaction.on_commit(lambda: invalidate_user_permissions([uid]))
    record_audit(
        actor=actor,
        action="user.toggle_active",
        target=target_user,
        changes={"is_active": {"old": old_state, "new": next_state}},
    )
    return target_user


@transaction.atomic
def reset_managed_user_password(*, actor: User, target_user: User, new_password: str) -> User:
    """Reset a managed user's password securely (password never stored in audit log)."""
    target_user.set_password(new_password)
    target_user.save(update_fields=["password", "updated_at"])
    record_audit(
        actor=actor,
        action="user.reset_password",
        target=target_user,
        changes={"password": {"old": AUDIT_REDACTED, "new": AUDIT_REDACTED}},
    )
    return target_user

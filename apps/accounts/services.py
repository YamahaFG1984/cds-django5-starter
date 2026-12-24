"""Pure write services for apps.accounts (strictly zero HttpRequest coupling — ADR-007)."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.ratelimit import reset_login_failures
from apps.core.context import get_request_context


@transaction.atomic
def record_successful_login(*, user: User, identifier: str = "") -> User:
    """Persist last_login_ip from contextvars and clear account rate-limit counters."""
    ctx = get_request_context()
    client_ip = ctx.client_ip if ctx and ctx.client_ip else None
    if client_ip and user.last_login_ip != client_ip:
        user.last_login_ip = client_ip
        user.save(update_fields=["last_login_ip", "updated_at"])

    ident = identifier or user.username
    transaction.on_commit(lambda: reset_login_failures(identifier=ident))
    return user


@transaction.atomic
def update_user_profile(
    *,
    actor: User,
    display_name: str,
    email: str,
    phone: str = "",
    avatar=None,
    clear_avatar: bool = False,
) -> User:
    """Update the authenticated user's own profile fields safely."""
    clean_email = User.objects.normalize_email(email)
    clean_phone = phone.strip()

    actor.display_name = display_name.strip()
    actor.email = clean_email

    if clean_phone != actor.phone:
        actor.phone = clean_phone
        # Changing phone resets verification status until verified via future SMS OTP flow
        actor.phone_verified_at = None

    if clear_avatar and actor.avatar:
        actor.avatar.delete(save=False)
        actor.avatar = ""
    elif avatar is not None:
        actor.avatar = avatar

    actor.full_clean()
    actor.save()
    return actor


@transaction.atomic
def change_user_password(*, actor: User, new_password: str) -> User:
    """Hash and persist a new password for the user."""
    actor.set_password(new_password)
    actor.save(update_fields=["password", "updated_at"])
    return actor


@transaction.atomic
def mark_phone_verified(*, actor: User, phone: str) -> User:
    """Bind and mark a phone number as verified (for future SMS OTP onboarding)."""
    actor.phone = phone.strip()
    actor.phone_verified_at = timezone.now()
    actor.full_clean()
    actor.save(update_fields=["phone", "phone_verified_at", "updated_at"])
    return actor

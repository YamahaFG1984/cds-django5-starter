"""Authentication backends supporting username, email, and future verified phone OTP."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from apps.accounts.otp import is_sms_login_enabled, verify_login_otp

UserModel = get_user_model()


class IdentifierModelBackend(ModelBackend):
    """Authenticate with username, email (case-insensitive), or verified phone + password."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get(UserModel.USERNAME_FIELD) or "").strip()
        if not identifier or password is None:
            return None

        user = (
            UserModel._default_manager.filter(
                Q(username__iexact=identifier)
                | Q(email__iexact=identifier)
                | Q(phone=identifier, phone_verified_at__isnull=False)
            )
            .distinct()
            .first()
        )
        if user is None:
            # Mitigate timing-based account enumeration by running the password hasher
            UserModel().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class PhoneOTPBackend(ModelBackend):
    """Pluggable authentication backend for phone + SMS OTP login.

    Inactive by default until DJANGO_LOGIN_SMS_ENABLED=True and a real SMSProvider is configured.
    """

    def authenticate(self, request, phone=None, otp_code=None, **kwargs):
        if not is_sms_login_enabled():
            return None

        clean_phone = (phone or "").strip()
        clean_code = (otp_code or "").strip()
        if not clean_phone or not clean_code:
            return None

        if not verify_login_otp(clean_phone, clean_code):
            return None

        user = UserModel._default_manager.filter(phone=clean_phone).first()
        if user is not None and self.user_can_authenticate(user):
            return user
        return None

"""Extensible phone SMS OTP login seam (disabled until an SMSProvider is configured).

To enable phone OTP login in a downstream system:
1. Implement `SMSProvider` (e.g., Aliyun SMS / Tencent Cloud SMS / Twilio).
2. Configure `SMS_PROVIDER_PATH = "path.to.MySMSProvider"` and `DJANGO_LOGIN_SMS_ENABLED=True`.
3. No User model migration or login template rewrite is required.
"""

import hmac
import re
import secrets
from typing import Protocol

from django.conf import settings
from django.core.cache import cache
from django.utils.module_loading import import_string

PHONE_PATTERN = re.compile(r"^\+?[0-9]{7,18}$")


class SMSLoginDisabledError(RuntimeError):
    """Raised when SMS OTP operations are invoked while SMS login is disabled."""


class OTPCooldownError(RuntimeError):
    """Raised when a phone requests a new OTP before the cooldown window expires."""


class SMSProvider(Protocol):
    """Contract for pluggable SMS delivery adapters."""

    def send_code(self, phone: str, code: str, *, scene: str = "login") -> None:
        """Deliver a one-time verification code to the specified phone number."""


def is_sms_login_enabled() -> bool:
    return bool(getattr(settings, "LOGIN_SMS_ENABLED", False))


def get_sms_provider() -> SMSProvider:
    provider_path = getattr(settings, "SMS_PROVIDER_PATH", "")
    if not provider_path:
        raise SMSLoginDisabledError("SMS_PROVIDER_PATH is not configured.")
    provider_cls = import_string(provider_path)
    return provider_cls()


def _otp_cache_key(phone: str, scene: str = "login") -> str:
    return f"auth:otp:{scene}:{phone.strip()}"


def _cooldown_cache_key(phone: str, scene: str = "login") -> str:
    return f"auth:otp:cooldown:{scene}:{phone.strip()}"


def issue_login_otp(phone: str, *, provider: SMSProvider | None = None) -> str:
    """Generate a 6-digit OTP, store it in Redis/cache with cooldown, and dispatch via provider."""
    if not is_sms_login_enabled():
        raise SMSLoginDisabledError("Phone SMS OTP login is currently disabled.")

    clean_phone = phone.strip()
    if not PHONE_PATTERN.match(clean_phone):
        raise ValueError("Invalid phone number format.")

    cooldown = int(getattr(settings, "LOGIN_OTP_COOLDOWN_SECONDS", 60))
    ttl = int(getattr(settings, "LOGIN_OTP_TTL_SECONDS", 300))

    if not cache.add(_cooldown_cache_key(clean_phone), "1", timeout=cooldown):
        raise OTPCooldownError("Please wait before requesting another verification code.")

    code = f"{secrets.randbelow(1_000_000):06d}"
    otp_key = _otp_cache_key(clean_phone)
    cooldown_key = _cooldown_cache_key(clean_phone)
    cache.set(otp_key, code, timeout=ttl)

    try:
        sms_provider = provider or get_sms_provider()
        sms_provider.send_code(clean_phone, code, scene="login")
    except Exception:
        cache.delete(otp_key)
        cache.delete(cooldown_key)
        raise
    return code


def verify_login_otp(phone: str, code: str) -> bool:
    """Constant-time verification of a one-time phone OTP; consumes code on match."""
    clean_phone = phone.strip()
    clean_code = code.strip()
    if not clean_phone or not clean_code:
        return False

    key = _otp_cache_key(clean_phone)
    expected = cache.get(key)
    if not expected:
        return False

    if hmac.compare_digest(str(expected), clean_code):
        cache.delete(key)
        return True
    return False

"""Comprehensive security & functional tests for apps.accounts (M3)."""

import json

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.otp import OTPCooldownError, SMSLoginDisabledError, issue_login_otp
from apps.accounts.services import mark_phone_verified
from apps.accounts.tests.factories import UserFactory


class DummySMSProvider:
    """In-memory SMSProvider stub used to test the future SMS OTP login seam."""

    sent: list[tuple[str, str, str]] = []

    def send_code(self, phone: str, code: str, *, scene: str = "login") -> None:
        self.__class__.sent.append((phone, code, scene))


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    DummySMSProvider.sent.clear()
    yield
    cache.clear()


@pytest.mark.django_db
def test_custom_user_partial_unique_phone_constraint_and_public_id():
    u1 = UserFactory(phone="")
    u2 = UserFactory(phone="")
    assert u1.public_id != u2.public_id

    UserFactory(phone="13800138000")
    with pytest.raises(IntegrityError):
        UserFactory(phone="13800138000")


@pytest.mark.django_db
def test_login_supports_username_email_and_verified_phone(client):
    user = UserFactory(username="alice", email="Alice@Example.com", phone="13900139000")

    # 1. Login by case-insensitive email
    resp = client.post(
        reverse("accounts:login"),
        {"identifier": "alice@example.com", "password": "StrongPass123!"},
        REMOTE_ADDR="198.51.100.7",
    )
    assert resp.status_code == 302
    assert resp["Location"] == "/"
    user.refresh_from_db()
    assert user.last_login_ip == "198.51.100.7"
    client.post(reverse("accounts:logout"))

    # 2. Unverified phone cannot log in by phone identifier
    unverified_resp = client.post(
        reverse("accounts:login"),
        {"identifier": "13900139000", "password": "StrongPass123!"},
    )
    assert unverified_resp.status_code == 400

    # 3. Once verified, phone identifier works
    mark_phone_verified(actor=user, phone="13900139000")
    verified_resp = client.post(
        reverse("accounts:login"),
        {"identifier": "13900139000", "password": "StrongPass123!"},
    )
    assert verified_resp.status_code == 302
    assert verified_resp["Location"] == "/"


@pytest.mark.django_db
def test_inactive_user_cannot_login_and_existing_session_invalidated(client):
    user = UserFactory(username="bob")
    assert client.login(username="bob", password="StrongPass123!")
    assert client.get(reverse("ui:home")).status_code == 200

    user.is_active = False
    user.save(update_fields=["is_active"])

    # Existing session should no longer access protected page
    resp = client.get(reverse("ui:home"))
    assert resp.status_code == 302
    assert resp["Location"].startswith(reverse("accounts:login"))

    # Login attempt rejected
    login_resp = client.post(
        reverse("accounts:login"),
        {"identifier": "bob", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 400


@pytest.mark.django_db
def test_login_prevents_open_redirect_but_allows_safe_internal_next(client):
    UserFactory(username="carol")

    evil_resp = client.post(
        reverse("accounts:login"),
        {
            "identifier": "carol",
            "password": "StrongPass123!",
            "next": "https://evil.example/phish",
        },
    )
    assert evil_resp.status_code == 302
    assert evil_resp["Location"] == "/"

    client.post(reverse("accounts:logout"))
    safe_resp = client.post(
        reverse("accounts:login"),
        {
            "identifier": "carol",
            "password": "StrongPass123!",
            "next": "/accounts/profile/",
        },
    )
    assert safe_resp.status_code == 302
    assert safe_resp["Location"] == "/accounts/profile/"


@pytest.mark.django_db
def test_unauthenticated_htmx_request_receives_hx_redirect(client):
    resp = client.get(reverse("ui:home"), HTTP_HX_REQUEST="true")
    assert resp.status_code == 204
    assert resp["HX-Redirect"] == f"{reverse('accounts:login')}?next=/"


@pytest.mark.django_db
def test_login_rate_limiting_blocks_after_threshold_and_resets_on_success(
    client,
    django_capture_on_commit_callbacks,
):
    UserFactory(username="dave")
    url = reverse("accounts:login")

    with override_settings(LOGIN_RATE_LIMIT_MAX_ATTEMPTS=3, LOGIN_RATE_LIMIT_WINDOW_SECONDS=300):
        # 2 failures + 1 success should reset account counter via on_commit
        for _ in range(2):
            r = client.post(url, {"identifier": "dave", "password": "wrong"})
            assert r.status_code == 400
        with django_capture_on_commit_callbacks(execute=True):
            ok = client.post(url, {"identifier": "dave", "password": "StrongPass123!"})
        assert ok.status_code == 302
        client.post(reverse("accounts:logout"))

        # 3 consecutive failures trigger 429 lockout even with valid password
        for _ in range(3):
            r = client.post(
                url,
                {"identifier": "dave", "password": "wrong"},
                REMOTE_ADDR="198.51.100.99",
            )
            assert r.status_code == 400

        locked = client.post(
            url,
            {"identifier": "dave", "password": "StrongPass123!"},
            REMOTE_ADDR="198.51.100.99",
        )
        assert locked.status_code == 429
        assert "登录失败次数过多" in locked.content.decode()


@pytest.mark.django_db
def test_sms_otp_seam_disabled_by_default_and_works_when_enabled(client):
    # Disabled by default: tab hidden & endpoints 404
    page = client.get(reverse("accounts:login")).content.decode()
    assert "手机验证码登录" not in page
    assert (
        client.post(reverse("accounts:send_sms_code"), {"phone": "13800138001"}).status_code == 404
    )
    assert (
        client.post(
            reverse("accounts:login_sms"), {"phone": "13800138001", "otp_code": "123456"}
        ).status_code
        == 404
    )
    with pytest.raises(SMSLoginDisabledError):
        issue_login_otp("13800138001")

    # Enabled with pluggable SMSProvider: tab appears, send-code & OTP login work end-to-end
    user = UserFactory(
        username="smsuser",
        phone="13800138001",
        phone_verified_at=timezone.now(),
    )
    provider_path = f"{DummySMSProvider.__module__}.{DummySMSProvider.__qualname__}"
    with override_settings(
        LOGIN_SMS_ENABLED=True,
        SMS_PROVIDER_PATH=provider_path,
        LOGIN_OTP_COOLDOWN_SECONDS=60,
    ):
        enabled_page = client.get(reverse("accounts:login")).content.decode()
        assert "手机验证码登录" in enabled_page

        send_resp = client.post(
            reverse("accounts:send_sms_code"),
            {"phone": "13800138001"},
            HTTP_HX_REQUEST="true",
        )
        assert send_resp.status_code == 204
        assert json.loads(send_resp["HX-Trigger"])["showToast"]["level"] == "success"
        assert len(DummySMSProvider.sent) == 1
        sent_phone, sent_code, scene = DummySMSProvider.sent[0]
        assert (sent_phone, scene) == ("13800138001", "login")

        # Cooldown blocks immediate re-send
        with pytest.raises(OTPCooldownError):
            issue_login_otp("13800138001")

        # Wrong OTP rejected
        bad_otp = client.post(
            reverse("accounts:login_sms"),
            {"phone": "13800138001", "otp_code": "000000"},
        )
        assert bad_otp.status_code == 400

        # Valid OTP authenticates user and consumes code (cannot replay)
        ok_otp = client.post(
            reverse("accounts:login_sms"),
            {"phone": "13800138001", "otp_code": sent_code},
        )
        assert ok_otp.status_code == 302
        assert int(client.session["_auth_user_id"]) == user.pk

        client.post(reverse("accounts:logout"))
        replay = client.post(
            reverse("accounts:login_sms"),
            {"phone": "13800138001", "otp_code": sent_code},
        )
        assert replay.status_code == 400


@pytest.mark.django_db
def test_profile_update_password_change_and_post_only_logout(client):
    user = UserFactory(username="erin", email="erin@example.com")
    client.force_login(user)

    # Reject dangerous avatar extension
    bad_upload = client.post(
        reverse("accounts:profile"),
        {
            "display_name": "Erin",
            "email": "erin@example.com",
            "phone": "13700137000",
            "avatar": SimpleUploadedFile("evil.php", b"<?php echo 1; ?>"),
        },
    )
    assert bad_upload.status_code == 400

    # Valid profile update
    ok_profile = client.post(
        reverse("accounts:profile"),
        {
            "display_name": "Erin Updated",
            "email": "ERIN.NEW@example.com",
            "phone": "13700137000",
        },
    )
    assert ok_profile.status_code == 302
    user.refresh_from_db()
    assert user.display_name == "Erin Updated"
    assert user.email == "erin.new@example.com"
    assert user.phone == "13700137000"

    # Password change keeps session alive
    pwd_resp = client.post(
        reverse("accounts:password_change"),
        {
            "old_password": "StrongPass123!",
            "new_password1": "NewUltraStrong#2026",
            "new_password2": "NewUltraStrong#2026",
        },
    )
    assert pwd_resp.status_code == 302
    assert client.get(reverse("accounts:profile")).status_code == 200
    user.refresh_from_db()
    assert user.check_password("NewUltraStrong#2026")

    # Logout rejects GET (405) and accepts POST (302)
    assert client.get(reverse("accounts:logout")).status_code == 405
    logout_resp = client.post(reverse("accounts:logout"))
    assert logout_resp.status_code == 302
    assert client.get(reverse("accounts:profile")).status_code == 302

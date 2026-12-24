"""Authentication and account self-service views with open-redirect & rate-limit protection."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, update_session_auth_hash
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.forms import (
    PasswordLoginForm,
    ProfileForm,
    SMSLoginForm,
    StyledPasswordChangeForm,
)
from apps.accounts.otp import (
    PHONE_PATTERN,
    OTPCooldownError,
    SMSLoginDisabledError,
    is_sms_login_enabled,
    issue_login_otp,
)
from apps.accounts.ratelimit import is_login_rate_limited, record_login_failure
from apps.accounts.services import (
    change_user_password,
    record_successful_login,
    update_user_profile,
)
from apps.core.context import extract_client_ip
from apps.core.htmx import htmx_error_response, toast_response


def _safe_next_url(request: HttpRequest) -> str:
    candidate = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return str(getattr(settings, "LOGIN_REDIRECT_URL", "/"))


def _login_context(
    request: HttpRequest,
    *,
    password_form: PasswordLoginForm | None = None,
    sms_form: SMSLoginForm | None = None,
    active_tab: str = "password",
) -> dict:
    return {
        "form": password_form or PasswordLoginForm(),
        "sms_form": sms_form or SMSLoginForm(),
        "active_tab": active_tab,
        "next": request.POST.get("next") or request.GET.get("next") or "",
        "sms_login_enabled": is_sms_login_enabled(),
        "otp_cooldown_seconds": int(getattr(settings, "LOGIN_OTP_COOLDOWN_SECONDS", 60)),
    }


class LoginView(View):
    """Dual-mode login page (password active; SMS OTP tab ready via feature flag)."""

    template_name = "accounts/login.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        if request.user.is_authenticated:
            return redirect(_safe_next_url(request))
        return render(request, self.template_name, _login_context(request))

    def post(self, request: HttpRequest) -> HttpResponse:
        if request.user.is_authenticated:
            return redirect(_safe_next_url(request))

        form = PasswordLoginForm(request.POST)
        client_ip = extract_client_ip(request)

        if form.is_valid():
            identifier = form.cleaned_data["identifier"].strip()
            password = form.cleaned_data["password"]

            if is_login_rate_limited(client_ip=client_ip, identifier=identifier):
                form.add_error(None, _("登录失败次数过多，请 5 分钟后再试"))
                return render(
                    request,
                    self.template_name,
                    _login_context(request, password_form=form),
                    status=429,
                )

            user = authenticate(request, username=identifier, password=password)
            if user is not None:
                auth_login(request, user)
                if not form.cleaned_data.get("remember_me"):
                    request.session.set_expiry(0)
                record_successful_login(user=user, identifier=identifier)
                messages.success(
                    request, _("欢迎回来，%(name)s") % {"name": user.full_display_name}
                )
                return redirect(_safe_next_url(request))

            record_login_failure(client_ip=client_ip, identifier=identifier)
            form.add_error(None, _("账号或密码错误，或账号已被停用"))

        return render(
            request,
            self.template_name,
            _login_context(request, password_form=form),
            status=400,
        )


class SendSMSCodeView(View):
    """HTMX endpoint to dispatch a phone login OTP when SMS login is enabled."""

    def post(self, request: HttpRequest) -> HttpResponse:
        if not is_sms_login_enabled():
            raise Http404("SMS login is disabled")

        phone = (request.POST.get("phone") or "").strip()
        if not PHONE_PATTERN.match(phone):
            return htmx_error_response(_("请输入有效的手机号码"), status=400, level="warning")

        client_ip = extract_client_ip(request)
        if is_login_rate_limited(client_ip=client_ip, identifier=phone):
            return htmx_error_response(_("请求过于频繁，请稍后再试"), status=429, level="error")

        try:
            issue_login_otp(phone)
        except OTPCooldownError:
            return htmx_error_response(_("验证码已发送，请稍后再试"), status=429, level="warning")
        except SMSLoginDisabledError:
            raise Http404("SMS provider not configured") from None

        response = HttpResponse(status=204)
        return toast_response(response, _("验证码已发送，请注意查收短信"), level="success")


class SMSLoginView(View):
    """Phone + SMS OTP login submission endpoint (gated by LOGIN_SMS_ENABLED)."""

    template_name = "accounts/login.html"

    def post(self, request: HttpRequest) -> HttpResponse:
        if not is_sms_login_enabled():
            raise Http404("SMS login is disabled")
        if request.user.is_authenticated:
            return redirect(_safe_next_url(request))

        sms_form = SMSLoginForm(request.POST)
        client_ip = extract_client_ip(request)

        if sms_form.is_valid():
            phone = sms_form.cleaned_data["phone"]
            otp_code = sms_form.cleaned_data["otp_code"]

            if is_login_rate_limited(client_ip=client_ip, identifier=phone):
                sms_form.add_error(None, _("验证失败次数过多，请 5 分钟后再试"))
                return render(
                    request,
                    self.template_name,
                    _login_context(request, sms_form=sms_form, active_tab="sms"),
                    status=429,
                )

            user = authenticate(request, phone=phone, otp_code=otp_code)
            if user is not None:
                auth_login(request, user)
                record_successful_login(user=user, identifier=phone)
                messages.success(
                    request, _("欢迎回来，%(name)s") % {"name": user.full_display_name}
                )
                return redirect(_safe_next_url(request))

            record_login_failure(client_ip=client_ip, identifier=phone)
            sms_form.add_error(None, _("手机号未绑定有效账号或验证码错误"))

        return render(
            request,
            self.template_name,
            _login_context(request, sms_form=sms_form, active_tab="sms"),
            status=400,
        )


class LogoutView(View):
    """POST-only logout view preventing CSRF-less GET logout attacks."""

    def post(self, request: HttpRequest) -> HttpResponse:
        if request.user.is_authenticated:
            auth_logout(request)
            messages.info(request, _("您已安全退出登录"))
        return redirect(str(getattr(settings, "LOGOUT_REDIRECT_URL", "/accounts/login/")))


class ProfileView(LoginRequiredMixin, View):
    """Self-service profile view for editing display name, email, phone, and avatar."""

    template_name = "accounts/profile.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        form = ProfileForm(
            user=user,
            initial={
                "display_name": user.display_name,
                "email": user.email,
                "phone": user.phone,
            },
        )
        return render(request, self.template_name, {"form": form})

    def post(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        form = ProfileForm(request.POST, request.FILES, user=user)
        if form.is_valid():
            update_user_profile(
                actor=user,
                display_name=form.cleaned_data["display_name"],
                email=form.cleaned_data["email"],
                phone=form.cleaned_data["phone"],
                avatar=form.cleaned_data.get("avatar"),
                clear_avatar=bool(form.cleaned_data.get("clear_avatar")),
            )
            messages.success(request, _("个人资料已更新"))
            return redirect("accounts:profile")
        return render(request, self.template_name, {"form": form}, status=400)


class PasswordChangeView(LoginRequiredMixin, View):
    """Authenticated user password change view preserving the active session."""

    template_name = "accounts/password_change.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, {"form": StyledPasswordChangeForm(request.user)})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = change_user_password(
                actor=request.user,
                new_password=form.cleaned_data["new_password1"],
            )
            update_session_auth_hash(request, user)
            messages.success(request, _("密码已更新，当前会话保持有效"))
            return redirect("accounts:password_change")
        return render(request, self.template_name, {"form": form}, status=400)

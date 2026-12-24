"""Forms for login (password & future SMS OTP), profile editing, and password change."""

from django import forms
from django.contrib.auth.forms import PasswordChangeForm as DjangoPasswordChangeForm
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User, avatar_validator
from apps.accounts.otp import PHONE_PATTERN


class PasswordLoginForm(forms.Form):
    """Identifier (username/email/verified phone) + password login form."""

    identifier = forms.CharField(
        label=_("账号"),
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full",
                "placeholder": _("用户名 / 邮箱 / 已验证手机号"),
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label=_("密码"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "input input-bordered w-full",
                "placeholder": _("请输入密码"),
                "autocomplete": "current-password",
            }
        ),
    )
    remember_me = forms.BooleanField(
        label=_("保持登录状态"),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )


class SMSLoginForm(forms.Form):
    """Phone + 6-digit SMS OTP login form (activated when LOGIN_SMS_ENABLED=True)."""

    phone = forms.CharField(
        label=_("手机号"),
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full",
                "placeholder": _("请输入手机号"),
                "autocomplete": "tel",
            }
        ),
    )
    otp_code = forms.CharField(
        label=_("短信验证码"),
        max_length=8,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full",
                "placeholder": _("请输入 6 位验证码"),
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
            }
        ),
    )

    def clean_phone(self) -> str:
        phone = self.cleaned_data["phone"].strip()
        if not PHONE_PATTERN.match(phone):
            raise forms.ValidationError(_("请输入有效的手机号码"))
        return phone


class ProfileForm(forms.Form):
    """Authenticated user's self-service profile form."""

    display_name = forms.CharField(
        label=_("显示名称"),
        max_length=64,
        required=False,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    email = forms.EmailField(
        label=_("邮箱"),
        widget=forms.EmailInput(attrs={"class": "input input-bordered w-full"}),
    )
    phone = forms.CharField(
        label=_("手机号（预留短信登录绑定）"),
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full",
                "placeholder": _("选填，例如 13800138000"),
            }
        ),
    )
    avatar = forms.FileField(
        label=_("头像"),
        required=False,
        validators=[avatar_validator],
        widget=forms.ClearableFileInput(
            attrs={"class": "file-input file-input-bordered w-full", "accept": "image/*"}
        ),
    )
    clear_avatar = forms.BooleanField(
        label=_("清除当前头像"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm"}),
    )

    def __init__(self, *args, user: User, **kwargs) -> None:
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.exclude(pk=self.user.pk).filter(email__iexact=email).exists():
            raise forms.ValidationError(_("该邮箱已被其他账号使用"))
        return email

    def clean_phone(self) -> str:
        phone = self.cleaned_data["phone"].strip()
        if not phone:
            return ""
        if not PHONE_PATTERN.match(phone):
            raise forms.ValidationError(_("请输入有效的手机号码（7-18位数字）"))
        if User.objects.exclude(pk=self.user.pk).filter(phone=phone).exists():
            raise forms.ValidationError(_("该手机号已被其他账号绑定"))
        return phone


class StyledPasswordChangeForm(DjangoPasswordChangeForm):
    """Django PasswordChangeForm styled with DaisyUI inputs."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "input input-bordered w-full"})

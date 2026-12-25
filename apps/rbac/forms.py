"""Forms for RBAC user management and role permission matrix."""

from django import forms
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.accounts.otp import PHONE_PATTERN
from apps.rbac.models import Role


class ManagedUserCreateForm(forms.Form):
    """Form for creating a new user and assigning initial RBAC roles."""

    username = forms.CharField(
        label=_("用户名"),
        max_length=150,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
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
        label=_("手机号"),
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    password = forms.CharField(
        label=_("初始密码"),
        strip=False,
        widget=forms.PasswordInput(attrs={"class": "input input-bordered w-full"}),
    )
    is_active = forms.BooleanField(
        label=_("启用状态"),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )
    roles = forms.ModelMultipleChoiceField(
        label=_("分配角色"),
        queryset=Role.objects.filter(is_active=True).order_by("code"),
        required=False,
        widget=forms.SelectMultiple(
            attrs={
                "class": "w-full",
                "data-tom-select": "multi",
                "placeholder": _("搜索并选择角色..."),
            }
        ),
    )

    def clean_username(self) -> str:
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(_("该用户名已存在"))
        return username

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_("该邮箱已被使用"))
        return email

    def clean_phone(self) -> str:
        phone = self.cleaned_data["phone"].strip()
        if not phone:
            return ""
        if not PHONE_PATTERN.match(phone):
            raise forms.ValidationError(_("请输入有效的手机号码"))
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError(_("该手机号已被绑定"))
        return phone

    def clean_password(self) -> str:
        password = self.cleaned_data["password"]
        validate_password(password)
        return password


class ManagedUserUpdateForm(forms.Form):
    """Form for editing an existing user's profile, status, and assigned RBAC roles."""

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
        label=_("手机号"),
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    is_active = forms.BooleanField(
        label=_("启用状态"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )
    roles = forms.ModelMultipleChoiceField(
        label=_("分配角色"),
        queryset=Role.objects.all().order_by("-is_active", "code"),
        required=False,
        widget=forms.SelectMultiple(
            attrs={
                "class": "w-full",
                "data-tom-select": "multi",
                "placeholder": _("搜索并选择角色..."),
            }
        ),
    )

    def __init__(self, *args, target_user: User, **kwargs) -> None:
        self.target_user = target_user
        super().__init__(*args, **kwargs)

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.exclude(pk=self.target_user.pk).filter(email__iexact=email).exists():
            raise forms.ValidationError(_("该邮箱已被其他用户使用"))
        return email

    def clean_phone(self) -> str:
        phone = self.cleaned_data["phone"].strip()
        if not phone:
            return ""
        if not PHONE_PATTERN.match(phone):
            raise forms.ValidationError(_("请输入有效的手机号码"))
        if User.objects.exclude(pk=self.target_user.pk).filter(phone=phone).exists():
            raise forms.ValidationError(_("该手机号已被其他用户绑定"))
        return phone


class ManagedUserResetPasswordForm(forms.Form):
    """Admin form to reset a managed user's password."""

    new_password1 = forms.CharField(
        label=_("新密码"),
        strip=False,
        widget=forms.PasswordInput(attrs={"class": "input input-bordered w-full"}),
    )
    new_password2 = forms.CharField(
        label=_("确认新密码"),
        strip=False,
        widget=forms.PasswordInput(attrs={"class": "input input-bordered w-full"}),
    )

    def __init__(self, *args, target_user: User, **kwargs) -> None:
        self.target_user = target_user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password1")
        p2 = cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", _("两次输入的密码不一致"))
        elif p1:
            validate_password(p1, self.target_user)
        return cleaned


class RoleForm(forms.Form):
    """Form for creating or updating an RBAC Role and its permission matrix."""

    code = forms.SlugField(
        label=_("角色编码"),
        max_length=64,
        widget=forms.TextInput(
            attrs={"class": "input input-bordered w-full font-mono", "placeholder": "e.g. operator"}
        ),
    )
    name = forms.CharField(
        label=_("角色名称"),
        max_length=64,
        widget=forms.TextInput(
            attrs={"class": "input input-bordered w-full", "placeholder": "例如：运营专员"}
        ),
    )
    description = forms.CharField(
        label=_("描述"),
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    is_active = forms.BooleanField(
        label=_("启用状态"),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )
    permissions = forms.ModelMultipleChoiceField(
        label=_("权限矩阵"),
        queryset=Permission.objects.select_related("content_type").all(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )

    def __init__(self, *args, role: Role | None = None, **kwargs) -> None:
        self.role = role
        super().__init__(*args, **kwargs)
        if role is not None:
            self.fields["code"].disabled = True
            self.fields["code"].initial = role.code

    def clean_code(self) -> str:
        if self.role is not None:
            return self.role.code
        code = self.cleaned_data["code"].strip().lower()
        if Role.objects.filter(code=code).exists():
            raise forms.ValidationError(_("该角色编码已存在"))
        return code

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        qs = Role.objects.filter(name=name)
        if self.role is not None:
            qs = qs.exclude(pk=self.role.pk)
        if qs.exists():
            raise forms.ValidationError(_("该角色名称已存在"))
        return name

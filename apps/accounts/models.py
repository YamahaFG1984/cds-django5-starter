"""Custom User model with Day-1 phone OTP readiness and PostgreSQL partial uniqueness."""

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.models import PublicIDModel, TimeStampedModel
from apps.core.storage import (
    DEFAULT_ALLOWED_IMAGE_EXTENSIONS,
    FileExtensionAndSizeValidator,
    hashed_upload_to,
)

avatar_validator = FileExtensionAndSizeValidator(
    allowed_extensions=DEFAULT_ALLOWED_IMAGE_EXTENSIONS,
    max_size_bytes=2 * 1024 * 1024,  # 2 MiB
)


class CustomUserManager(UserManager):
    """User manager normalizing emails and optional phone numbers."""

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        return super().normalize_email(email or "").strip().lower()

    def create_user(self, username, email=None, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address.")
        email = self.normalize_email(email)
        return super().create_user(username, email=email, password=password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        if not email:
            raise ValueError("Superusers must have an email address.")
        email = self.normalize_email(email)
        return super().create_superuser(username, email=email, password=password, **extra_fields)


class User(TimeStampedModel, PublicIDModel, AbstractUser):
    """Project-wide custom User model (AUTH_USER_MODEL = 'accounts.User')."""

    email = models.EmailField(_("邮箱"), unique=True)
    phone = models.CharField(_("手机号"), max_length=20, blank=True, default="")
    phone_verified_at = models.DateTimeField(_("手机验证时间"), null=True, blank=True)
    display_name = models.CharField(_("显示名称"), max_length=64, blank=True, default="")
    avatar = models.FileField(
        _("头像"),
        upload_to=hashed_upload_to("avatars"),
        validators=[avatar_validator],
        blank=True,
        default="",
    )
    last_login_ip = models.GenericIPAddressField(_("最后登录 IP"), null=True, blank=True)

    objects = CustomUserManager()

    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = _("用户")
        verbose_name_plural = _("用户")
        ordering = ["-date_joined"]
        constraints = [
            models.UniqueConstraint(
                fields=["phone"],
                condition=~Q(phone=""),
                name="uniq_accounts_user_nonempty_phone",
            ),
        ]
        indexes = [
            models.Index(fields=["is_active", "-date_joined"], name="idx_user_active_joined"),
        ]

    @property
    def full_display_name(self) -> str:
        return self.display_name.strip() or self.get_full_name().strip() or self.username

    @property
    def is_phone_verified(self) -> bool:
        return bool(self.phone and self.phone_verified_at)

    def __str__(self) -> str:
        return f"{self.full_display_name} ({self.username})"

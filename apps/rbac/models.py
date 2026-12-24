"""Role model linking custom users to Django's native auth.Permission."""

from django.conf import settings
from django.contrib.auth.models import Permission
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


class Role(TimeStampedModel):
    """Lightweight RBAC Role backed by Django's built-in Permission table."""

    code = models.SlugField(_("角色编码"), max_length=64, unique=True)
    name = models.CharField(_("角色名称"), max_length=64, unique=True)
    description = models.CharField(_("描述"), max_length=255, blank=True, default="")
    is_active = models.BooleanField(_("启用"), default=True, db_index=True)
    is_builtin = models.BooleanField(_("系统内置"), default=False)
    permissions = models.ManyToManyField(
        Permission,
        verbose_name=_("权限集合"),
        blank=True,
        related_name="rbac_roles",
    )
    users = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name=_("关联用户"),
        blank=True,
        related_name="rbac_roles",
    )

    class Meta:
        verbose_name = _("角色")
        verbose_name_plural = _("角色")
        ordering = ["-is_builtin", "code"]
        indexes = [
            models.Index(fields=["is_active", "code"], name="idx_role_active_code"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"

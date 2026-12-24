"""Announcement reference model opting into TimeStamped, PublicID, and SoftDelete mixins."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import PublicIDModel, SoftDeleteModel, TimeStampedModel

DEFAULT_LEVEL_CHOICES: tuple[tuple[str, str], ...] = (
    ("info", "普通通知"),
    ("warning", "重要提醒"),
    ("error", "紧急公告"),
)


class Announcement(TimeStampedModel, PublicIDModel, SoftDeleteModel):
    """Reference business entity showcasing zero-invasion platform integration."""

    title = models.CharField(_("公告标题"), max_length=120)
    level = models.CharField(_("公告级别"), max_length=32, default="info", db_index=True)
    content = models.TextField(_("公告正文"), blank=True, default="")
    is_pinned = models.BooleanField(_("置顶"), default=False, db_index=True)
    is_published = models.BooleanField(_("已发布"), default=True, db_index=True)
    published_at = models.DateTimeField(_("发布时间"), null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="demo_announcements",
        verbose_name=_("发布人"),
    )

    class Meta:
        verbose_name = _("系统公告")
        verbose_name_plural = _("系统公告")
        ordering = ["-is_pinned", "-created_at"]
        indexes = [
            models.Index(fields=["-is_pinned", "-created_at"], name="idx_demo_ann_pin_created"),
        ]

    def __str__(self) -> str:
        return self.title

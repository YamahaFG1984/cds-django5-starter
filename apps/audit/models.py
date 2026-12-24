"""Read-only AuditLog model storing structured JSONB diffs and request trace metadata."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditLog(models.Model):
    """Immutable operational audit trail entry (view-only in UI & Django Admin)."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        verbose_name=_("操作人"),
    )
    actor_username = models.CharField(
        _("操作人快照"),
        max_length=150,
        blank=True,
        default="",
        db_index=True,
    )
    action = models.CharField(_("操作动作"), max_length=64, db_index=True)
    target_model = models.CharField(
        _("目标模型"),
        max_length=128,
        blank=True,
        default="",
        db_index=True,
    )
    target_id = models.CharField(_("目标 ID"), max_length=64, blank=True, default="")
    target_repr = models.CharField(_("目标摘要"), max_length=255, blank=True, default="")
    changes = models.JSONField(_("变更对比"), default=dict, blank=True)
    ip_address = models.GenericIPAddressField(_("客户端 IP"), null=True, blank=True)
    user_agent = models.CharField(_("User-Agent"), max_length=512, blank=True, default="")
    request_id = models.CharField(
        _("链路 ID"), max_length=64, blank=True, default="", db_index=True
    )
    created_at = models.DateTimeField(_("操作时间"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("审计日志")
        verbose_name_plural = _("审计日志")
        ordering = ["-created_at", "-id"]
        default_permissions = ("view",)
        indexes = [
            models.Index(fields=["-created_at", "action"], name="idx_audit_created_action"),
            models.Index(fields=["target_model", "target_id"], name="idx_audit_target"),
        ]

    def __str__(self) -> str:
        who = self.actor_username or "system"
        return f"[{self.action}] {who} -> {self.target_model}:{self.target_id}"

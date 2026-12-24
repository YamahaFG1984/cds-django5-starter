"""Models for reusable data dictionaries and typed dynamic system settings."""

import json
import re
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel

SETTING_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
SECRET_MASK = "••••••"


class BadgeStyle(models.TextChoices):
    NEUTRAL = "neutral", _("中性 Neutral")
    PRIMARY = "primary", _("主色 Primary")
    SECONDARY = "secondary", _("次色 Secondary")
    ACCENT = "accent", _("强调 Accent")
    INFO = "info", _("信息 Info")
    SUCCESS = "success", _("成功 Success")
    WARNING = "warning", _("警告 Warning")
    ERROR = "error", _("危险 Error")
    GHOST = "ghost", _("浅灰 Ghost")


class DictType(TimeStampedModel):
    """Dictionary category identified by a unique slug code (e.g. `announcement_level`)."""

    code = models.SlugField(_("字典编码"), max_length=64, unique=True)
    name = models.CharField(_("字典名称"), max_length=64)
    description = models.CharField(_("描述"), max_length=255, blank=True, default="")
    is_active = models.BooleanField(_("启用"), default=True, db_index=True)

    class Meta:
        verbose_name = _("数据字典类型")
        verbose_name_plural = _("数据字典类型")
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class DictItem(TimeStampedModel):
    """Single option belonging to a DictType with DaisyUI badge style metadata."""

    dict_type = models.ForeignKey(
        DictType,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("字典类型"),
    )
    value = models.CharField(_("存储值"), max_length=64)
    label = models.CharField(_("显示标签"), max_length=64)
    badge_style = models.CharField(
        _("徽章样式"),
        max_length=32,
        choices=BadgeStyle.choices,
        default=BadgeStyle.NEUTRAL,
    )
    sort_order = models.PositiveIntegerField(_("排序"), default=100)
    is_active = models.BooleanField(_("启用"), default=True)

    class Meta:
        verbose_name = _("数据字典项")
        verbose_name_plural = _("数据字典项")
        ordering = ["sort_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["dict_type", "value"],
                name="uniq_dictitem_type_value",
            ),
        ]
        indexes = [
            models.Index(fields=["dict_type", "sort_order"], name="idx_dictitem_type_order"),
        ]

    def __str__(self) -> str:
        return f"{self.dict_type.code}:{self.value} ({self.label})"


def parse_setting_value(value_type: str, raw_value: str) -> Any:
    """Strictly parse a SystemSetting raw string into its declared Python type."""
    if value_type == SystemSetting.ValueType.STR:
        return raw_value
    if value_type == SystemSetting.ValueType.INT:
        try:
            return int(raw_value.strip())
        except (TypeError, ValueError) as exc:
            raise ValidationError(_("整型配置必须是有效的整数")) from exc
    if value_type == SystemSetting.ValueType.BOOL:
        lowered = raw_value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
        raise ValidationError(_("布尔配置仅支持 true/false、1/0、yes/no 或 on/off"))
    if value_type == SystemSetting.ValueType.JSON:
        try:
            return json.loads(raw_value)
        except json.JSONDecodeError as exc:
            raise ValidationError(_("JSON 配置格式无效：%(err)s") % {"err": exc.msg}) from exc
    raise ValidationError(_("不支持的配置类型：%(vt)s") % {"vt": value_type})


class SystemSetting(TimeStampedModel):
    """Typed runtime configuration entry cached in Redis with optional secret masking."""

    class ValueType(models.TextChoices):
        STR = "str", _("字符串 str")
        INT = "int", _("整数 int")
        BOOL = "bool", _("布尔 bool")
        JSON = "json", _("JSON json")

    key = models.CharField(_("配置键"), max_length=128, unique=True)
    value_type = models.CharField(
        _("值类型"),
        max_length=16,
        choices=ValueType.choices,
        default=ValueType.STR,
    )
    raw_value = models.TextField(_("配置值"), blank=True, default="")
    is_secret = models.BooleanField(_("敏感配置"), default=False)
    description = models.CharField(_("说明"), max_length=255, blank=True, default="")

    class Meta:
        verbose_name = _("系统配置")
        verbose_name_plural = _("系统配置")
        ordering = ["key"]

    def clean(self) -> None:
        super().clean()
        clean_key = (self.key or "").strip().lower()
        if not SETTING_KEY_RE.match(clean_key):
            raise ValidationError(
                {"key": _("配置键只能包含小写字母、数字、点(.)、下划线(_)和短横线(-)")}
            )
        self.key = clean_key
        parse_setting_value(self.value_type, self.raw_value)

    @property
    def masked_value(self) -> str:
        if self.is_secret:
            return SECRET_MASK if self.raw_value else ""
        return self.raw_value

    def typed_value(self) -> Any:
        return parse_setting_value(self.value_type, self.raw_value)

    def __str__(self) -> str:
        return f"{self.key} ({self.value_type})"

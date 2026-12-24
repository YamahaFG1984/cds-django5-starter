"""Forms for managing data dictionaries and typed system settings."""

from django import forms
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext_lazy as _

from apps.sysconfig.models import (
    SETTING_KEY_RE,
    BadgeStyle,
    DictItem,
    DictType,
    SystemSetting,
    parse_setting_value,
)


class DictTypeForm(forms.Form):
    """Create/edit form for DictType."""

    code = forms.SlugField(
        label=_("字典编码"),
        max_length=64,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full font-mono",
                "placeholder": "e.g. order_status",
            }
        ),
    )
    name = forms.CharField(
        label=_("字典名称"),
        max_length=64,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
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

    def __init__(self, *args, instance: DictType | None = None, **kwargs) -> None:
        self.instance = instance
        super().__init__(*args, **kwargs)
        if instance is not None:
            self.fields["code"].disabled = True
            self.fields["code"].initial = instance.code

    def clean_code(self) -> str:
        if self.instance is not None:
            return self.instance.code
        code = self.cleaned_data["code"].strip().lower()
        if DictType.objects.filter(code=code).exists():
            raise forms.ValidationError(_("该字典编码已存在"))
        return code


class DictItemForm(forms.Form):
    """Create/edit form for DictItem under a specific DictType."""

    value = forms.CharField(
        label=_("存储值"),
        max_length=64,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full font-mono"}),
    )
    label = forms.CharField(
        label=_("显示标签"),
        max_length=64,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    badge_style = forms.ChoiceField(
        label=_("徽章样式"),
        choices=BadgeStyle.choices,
        initial=BadgeStyle.NEUTRAL,
        widget=forms.Select(attrs={"class": "select select-bordered w-full"}),
    )
    sort_order = forms.IntegerField(
        label=_("排序（越小越靠前）"),
        min_value=0,
        initial=100,
        widget=forms.NumberInput(attrs={"class": "input input-bordered w-full"}),
    )
    is_active = forms.BooleanField(
        label=_("启用状态"),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )

    def __init__(
        self,
        *args,
        dict_type: DictType,
        instance: DictItem | None = None,
        **kwargs,
    ) -> None:
        self.dict_type = dict_type
        self.instance = instance
        super().__init__(*args, **kwargs)

    def clean_value(self) -> str:
        val = self.cleaned_data["value"].strip()
        qs = DictItem.objects.filter(dict_type=self.dict_type, value=val)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("该字典下已存在相同的存储值"))
        return val


class SystemSettingForm(forms.Form):
    """Create/edit form for typed SystemSetting with secret-safe edit semantics."""

    key = forms.CharField(
        label=_("配置键"),
        max_length=128,
        widget=forms.TextInput(
            attrs={
                "class": "input input-bordered w-full font-mono",
                "placeholder": "e.g. site.title",
            }
        ),
    )
    value_type = forms.ChoiceField(
        label=_("值类型"),
        choices=SystemSetting.ValueType.choices,
        initial=SystemSetting.ValueType.STR,
        widget=forms.Select(attrs={"class": "select select-bordered w-full"}),
    )
    raw_value = forms.CharField(
        label=_("配置值"),
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "textarea textarea-bordered w-full font-mono text-sm",
                "rows": 3,
                "placeholder": _("输入配置值（JSON 类型请填合法 JSON）"),
            }
        ),
    )
    is_secret = forms.BooleanField(
        label=_("敏感配置（列表与导出自动脱敏，编辑页不回显明文）"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-warning"}),
    )
    description = forms.CharField(
        label=_("说明"),
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )

    def __init__(self, *args, instance: SystemSetting | None = None, **kwargs) -> None:
        self.instance = instance
        super().__init__(*args, **kwargs)
        if instance is not None:
            self.fields["key"].disabled = True
            self.fields["key"].initial = instance.key
            if instance.is_secret:
                self.fields["raw_value"].help_text = _("留空则保持当前已加密/存储的敏感值不变")

    def clean_key(self) -> str:
        if self.instance is not None:
            return self.instance.key
        clean_key = self.cleaned_data["key"].strip().lower()
        if not SETTING_KEY_RE.match(clean_key):
            raise forms.ValidationError(
                _("配置键只能包含小写字母、数字、点(.)、下划线(_)和短横线(-)")
            )
        if SystemSetting.objects.filter(key=clean_key).exists():
            raise forms.ValidationError(_("该配置键已存在"))
        return clean_key

    def clean(self):
        cleaned = super().clean()
        value_type = cleaned.get("value_type")
        raw_value = cleaned.get("raw_value", "")
        is_secret = bool(cleaned.get("is_secret"))

        # Preserve existing secret value if left blank on edit
        if self.instance is not None and self.instance.is_secret and is_secret and raw_value == "":
            cleaned["raw_value"] = None
            return cleaned

        if value_type:
            try:
                parse_setting_value(value_type, raw_value)
            except DjangoValidationError as exc:
                self.add_error("raw_value", exc.messages)
        return cleaned

"""Forms for apps.demo integrating dynamically with apps.sysconfig dictionaries."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.demo.models import DEFAULT_LEVEL_CHOICES
from apps.sysconfig.cache import get_dict_choices


def get_announcement_level_choices() -> list[tuple[str, str]]:
    """Read choices from `announcement_level` dictionary if configured, else fallback defaults."""
    return get_dict_choices("announcement_level") or list(DEFAULT_LEVEL_CHOICES)


class AnnouncementForm(forms.Form):
    """Create/edit form for demo announcements."""

    title = forms.CharField(
        label=_("公告标题"),
        max_length=120,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full"}),
    )
    level = forms.ChoiceField(
        label=_("公告级别"),
        choices=DEFAULT_LEVEL_CHOICES,
        widget=forms.Select(attrs={"class": "select select-bordered w-full"}),
    )
    content = forms.CharField(
        label=_("公告正文"),
        required=False,
        widget=forms.Textarea(attrs={"class": "textarea textarea-bordered w-full", "rows": 4}),
    )
    is_pinned = forms.BooleanField(
        label=_("置顶显示"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-primary"}),
    )
    is_published = forms.BooleanField(
        label=_("立即发布"),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "checkbox checkbox-sm checkbox-success"}),
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["level"].choices = get_announcement_level_choices()

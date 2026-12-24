"""Django Admin registration for sysconfig models (superuser fallback)."""

from django.contrib import admin

from apps.sysconfig.models import DictItem, DictType, SystemSetting


class DictItemInline(admin.TabularInline):
    model = DictItem
    extra = 0


@admin.register(DictType)
class DictTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("code", "name")
    inlines = [DictItemInline]


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value_type", "masked_value", "is_secret", "updated_at")
    list_filter = ("value_type", "is_secret")
    search_fields = ("key", "description")

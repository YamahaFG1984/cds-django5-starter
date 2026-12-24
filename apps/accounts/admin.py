"""Django Admin registration for custom User (superuser fallback — ADR-002)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "email",
        "phone",
        "display_name",
        "is_active",
        "is_staff",
        "last_login_ip",
    )
    list_filter = ("is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email", "phone", "display_name")
    readonly_fields = ("public_id", "last_login", "last_login_ip", "date_joined", "updated_at")
    fieldsets = (
        *BaseUserAdmin.fieldsets,
        (
            _("扩展资料与安全"),
            {
                "fields": (
                    "public_id",
                    "display_name",
                    "phone",
                    "phone_verified_at",
                    "avatar",
                    "last_login_ip",
                )
            },
        ),
    )

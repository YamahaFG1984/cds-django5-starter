"""Django Admin registration for Role (superuser fallback)."""

from django.contrib import admin

from apps.rbac.models import Role


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active", "is_builtin", "updated_at")
    list_filter = ("is_active", "is_builtin")
    search_fields = ("code", "name", "description")
    filter_horizontal = ("permissions", "users")

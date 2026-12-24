"""Read-only Django Admin registration enforcing audit log immutability."""

from django.contrib import admin

from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "actor_username",
        "action",
        "target_model",
        "target_id",
        "ip_address",
    )
    list_filter = ("action", "target_model")
    search_fields = ("actor_username", "action", "target_repr", "request_id")
    readonly_fields = (
        "actor",
        "actor_username",
        "action",
        "target_model",
        "target_id",
        "target_repr",
        "changes",
        "ip_address",
        "user_agent",
        "request_id",
        "created_at",
    )

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

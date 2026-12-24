"""Read-only URL patterns for apps.audit (no edit or delete endpoints by design)."""

from django.urls import path

from apps.audit.views import AuditLogDetailView, AuditLogListView

app_name = "audit"

urlpatterns = [
    path("", AuditLogListView.as_view(), name="log_list"),
    path("<int:pk>/", AuditLogDetailView.as_view(), name="log_detail"),
]

"""URL patterns for apps.demo."""

from django.urls import path

from apps.demo.views import (
    AnnouncementCreateView,
    AnnouncementDeleteView,
    AnnouncementEditView,
    AnnouncementListView,
    AnnouncementTogglePublishView,
)

app_name = "demo"

urlpatterns = [
    path("announcements/", AnnouncementListView.as_view(), name="announcement_list"),
    path("announcements/create/", AnnouncementCreateView.as_view(), name="announcement_create"),
    path("announcements/<int:pk>/edit/", AnnouncementEditView.as_view(), name="announcement_edit"),
    path(
        "announcements/<int:pk>/toggle/",
        AnnouncementTogglePublishView.as_view(),
        name="announcement_toggle",
    ),
    path(
        "announcements/<int:pk>/delete/",
        AnnouncementDeleteView.as_view(),
        name="announcement_delete",
    ),
]

"""Django Admin registration for demo Announcement."""

from django.contrib import admin

from apps.demo.models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "is_pinned", "is_published", "author", "created_at")
    list_filter = ("level", "is_pinned", "is_published")
    search_fields = ("title", "content")

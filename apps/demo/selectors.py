"""Optimized read selectors for apps.demo announcements."""

from django.db.models import Q, QuerySet

from apps.demo.models import Announcement


def list_announcements(
    *,
    query: str = "",
    level: str = "",
    published: str = "",
) -> QuerySet[Announcement]:
    """Return active (non-soft-deleted) announcements with select_related('author')."""
    qs = Announcement.objects.select_related("author").order_by("-is_pinned", "-created_at", "-id")

    clean_q = query.strip()
    if clean_q:
        qs = qs.filter(Q(title__icontains=clean_q) | Q(content__icontains=clean_q))

    if level:
        qs = qs.filter(level=level.strip())

    if published == "yes":
        qs = qs.filter(is_published=True)
    elif published == "no":
        qs = qs.filter(is_published=False)

    return qs

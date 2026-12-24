"""Pure write services for apps.demo (zero HttpRequest — explicit audit logging)."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import build_changes_diff, record_audit
from apps.demo.models import Announcement


@transaction.atomic
def create_announcement(
    *,
    actor: User,
    title: str,
    level: str = "info",
    content: str = "",
    is_pinned: bool = False,
    is_published: bool = True,
) -> Announcement:
    obj = Announcement(
        title=title.strip(),
        level=level.strip() or "info",
        content=content.strip(),
        is_pinned=is_pinned,
        is_published=is_published,
        published_at=timezone.now() if is_published else None,
        author=actor,
    )
    obj.full_clean()
    obj.save()
    record_audit(
        actor=actor,
        action="demo.announcement.create",
        target=obj,
        changes=build_changes_diff(
            {},
            {
                "title": obj.title,
                "level": obj.level,
                "is_pinned": obj.is_pinned,
                "is_published": obj.is_published,
            },
        ),
    )
    return obj


@transaction.atomic
def update_announcement(
    *,
    actor: User,
    announcement: Announcement,
    title: str,
    level: str,
    content: str = "",
    is_pinned: bool = False,
    is_published: bool = True,
) -> Announcement:
    before = {
        "title": announcement.title,
        "level": announcement.level,
        "is_pinned": announcement.is_pinned,
        "is_published": announcement.is_published,
    }
    announcement.title = title.strip()
    announcement.level = level.strip() or "info"
    announcement.content = content.strip()
    announcement.is_pinned = is_pinned
    if is_published and not announcement.is_published:
        announcement.published_at = timezone.now()
    announcement.is_published = is_published
    announcement.full_clean()
    announcement.save()

    after = {
        "title": announcement.title,
        "level": announcement.level,
        "is_pinned": announcement.is_pinned,
        "is_published": announcement.is_published,
    }
    record_audit(
        actor=actor,
        action="demo.announcement.update",
        target=announcement,
        changes=build_changes_diff(before, after),
    )
    return announcement


@transaction.atomic
def toggle_announcement_publish(*, actor: User, announcement: Announcement) -> Announcement:
    old_val = announcement.is_published
    announcement.is_published = not old_val
    if announcement.is_published and announcement.published_at is None:
        announcement.published_at = timezone.now()
    announcement.save(update_fields=["is_published", "published_at", "updated_at"])
    record_audit(
        actor=actor,
        action="demo.announcement.toggle_publish",
        target=announcement,
        changes={"is_published": {"old": old_val, "new": announcement.is_published}},
    )
    return announcement


@transaction.atomic
def delete_announcement(*, actor: User, announcement: Announcement) -> None:
    """Soft-delete an announcement while recording an explicit audit trail."""
    announcement.soft_delete()
    record_audit(
        actor=actor,
        action="demo.announcement.delete",
        target=announcement,
        changes={"deleted_at": {"old": None, "new": announcement.deleted_at}},
    )

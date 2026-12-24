"""Opt-in abstract model mixins (zero forced inheritance for business apps)."""

import uuid

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    """Opt-in mixin adding UTC-backed creation and update timestamps."""

    created_at = models.DateTimeField(_("创建时间"), auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(_("更新时间"), auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    """Opt-in mixin replacing the primary key with a UUID4 field."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class PublicIDModel(models.Model):
    """Opt-in mixin adding an indexed external UUID while keeping BigAutoField PK (ADR-011)."""

    public_id = models.UUIDField(
        _("公开标识"),
        default=uuid.uuid4,
        unique=True,
        db_index=True,
        editable=False,
    )

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    """QuerySet supporting soft deletion and restoration."""

    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def deleted(self):
        return self.filter(deleted_at__isnull=False)

    def soft_delete(self) -> int:
        return self.alive().update(deleted_at=timezone.now())

    def restore(self) -> int:
        return self.deleted().update(deleted_at=None)


class SoftDeleteManager(models.Manager):
    """Default manager returning only non-deleted rows."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db).alive()


class AllObjectsManager(models.Manager):
    """Unfiltered manager returning both alive and soft-deleted rows."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db)


class SoftDeleteModel(models.Model):
    """Opt-in mixin providing nullable deleted_at soft deletion."""

    deleted_at = models.DateTimeField(_("删除时间"), null=True, blank=True, db_index=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def restore(self) -> None:
        self.deleted_at = None
        self.save(update_fields=["deleted_at"])

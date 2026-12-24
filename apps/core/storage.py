"""Django 5 STORAGES-compatible safe file upload validators and path builders (ADR-011)."""

import os
import posixpath
import uuid
from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _

DEFAULT_ALLOWED_IMAGE_EXTENSIONS: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp", ".gif")
DEFAULT_ALLOWED_DOC_EXTENSIONS: tuple[str, ...] = (".pdf", ".csv", ".xlsx", ".docx", ".txt")
DEFAULT_MAX_UPLOAD_SIZE: int = 5 * 1024 * 1024  # 5 MiB


@deconstructible
class FileExtensionAndSizeValidator:
    """Validate uploaded file extension allowlist and maximum byte size."""

    def __init__(
        self,
        *,
        allowed_extensions: Iterable[str] = DEFAULT_ALLOWED_IMAGE_EXTENSIONS,
        max_size_bytes: int = DEFAULT_MAX_UPLOAD_SIZE,
    ) -> None:
        self.allowed_extensions = tuple(
            ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in allowed_extensions
        )
        self.max_size_bytes = max_size_bytes

    def __call__(self, value) -> None:
        filename = getattr(value, "name", "") or ""
        ext = os.path.splitext(filename)[1].lower()
        if ext not in self.allowed_extensions:
            raise ValidationError(
                _("不支持的文件类型 %(ext)s，仅允许：%(allowed)s"),
                code="invalid_extension",
                params={"ext": ext or "(none)", "allowed": ", ".join(self.allowed_extensions)},
            )

        file_size = getattr(value, "size", None)
        if file_size is not None and file_size > self.max_size_bytes:
            max_mb = round(self.max_size_bytes / (1024 * 1024), 2)
            raise ValidationError(
                _("文件过大，最大允许 %(max_mb)s MB"),
                code="file_too_large",
                params={"max_mb": max_mb},
            )

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, FileExtensionAndSizeValidator)
            and self.allowed_extensions == other.allowed_extensions
            and self.max_size_bytes == other.max_size_bytes
        )


@deconstructible
class HashedUploadTo:
    """Generate date-partitioned UUID upload paths preventing traversal & filename collisions."""

    def __init__(self, prefix: str = "uploads") -> None:
        clean_prefix = prefix.strip("/").replace("\\", "/")
        if not clean_prefix or ".." in clean_prefix.split("/"):
            raise ValueError(f"Invalid upload prefix: {prefix!r}")
        self.prefix = clean_prefix

    def __call__(self, instance, filename: str) -> str:
        ext = os.path.splitext(os.path.basename(filename))[1].lower()
        now = timezone.now()
        return posixpath.join(
            self.prefix,
            f"{now.year:04d}",
            f"{now.month:02d}",
            f"{uuid.uuid4().hex}{ext}",
        )

    def __eq__(self, other: object) -> bool:
        return isinstance(other, HashedUploadTo) and self.prefix == other.prefix


def hashed_upload_to(prefix: str = "uploads") -> HashedUploadTo:
    """Factory returning a migration-serializable upload_to callable."""
    return HashedUploadTo(prefix=prefix)

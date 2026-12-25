"""Safe, low-memory streaming CSV export with OWASP formula-injection sanitization (ADR-012)."""

import csv
import datetime
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import Any
from urllib.parse import quote

from django.db.models import QuerySet
from django.http import StreamingHttpResponse
from django.utils import timezone

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

ExportField = tuple[str, str | Callable[[Any], Any]]


class _EchoBuffer:
    """Minimal write-only buffer enabling csv.writer to yield rows lazily."""

    def write(self, value: str) -> str:
        return value


def sanitize_csv_cell(value: Any) -> str:
    """Format a Python value for CSV and neutralize spreadsheet formula injection."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, datetime.datetime):
        dt = timezone.localtime(value) if timezone.is_aware(value) else value
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, datetime.date):
        return value.isoformat()

    text = str(value)
    if text and (text[0] in _FORMULA_PREFIXES or text.lstrip(" ")[0:1] in _FORMULA_PREFIXES):
        return f"'{text}"
    return text


def _extract_attr(obj: Any, accessor: str | Callable[[Any], Any]) -> Any:
    if callable(accessor):
        return accessor(obj)

    current = obj
    for part in accessor.split("."):
        if current is None:
            return ""
        current = current.get(part) if isinstance(current, dict) else getattr(current, part, None)
        if callable(current):
            current = current()
    return current


def _iter_csv_chunks(
    objects: Iterable[Any],
    fields: Sequence[ExportField],
    *,
    chunk_size: int = 1000,
) -> Iterator[bytes]:
    writer = csv.writer(_EchoBuffer())
    # Emit UTF-8 BOM first so Excel opens Chinese CSVs cleanly without mojibake
    headers = [sanitize_csv_cell(label) for label, _ in fields]
    yield ("\ufeff" + writer.writerow(headers)).encode("utf-8")

    iterable = objects.iterator(chunk_size=chunk_size) if isinstance(objects, QuerySet) else objects
    for obj in iterable:
        row = [sanitize_csv_cell(_extract_attr(obj, accessor)) for _, accessor in fields]
        yield writer.writerow(row).encode("utf-8")


def build_content_disposition(filename: str) -> str:
    """Build a header-injection-safe Content-Disposition value with RFC 5987 UTF-8 fallback."""
    clean = filename.replace("\r", "").replace("\n", "").replace('"', "").strip() or "export.csv"
    if not clean.lower().endswith(".csv"):
        clean = f"{clean}.csv"
    ascii_fallback = _SAFE_FILENAME_RE.sub("_", clean).strip("._") or "export.csv"
    if not ascii_fallback.lower().endswith(".csv"):
        ascii_fallback = f"{ascii_fallback}.csv"
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{quote(clean)}"


def stream_csv_response(
    objects: Iterable[Any],
    fields: Sequence[ExportField],
    *,
    filename: str = "export.csv",
    chunk_size: int = 1000,
) -> StreamingHttpResponse:
    """Return a StreamingHttpResponse exporting objects lazily with formula protection."""
    response = StreamingHttpResponse(
        _iter_csv_chunks(objects, fields, chunk_size=chunk_size),
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = build_content_disposition(filename)
    response["X-Content-Type-Options"] = "nosniff"
    # Disable Nginx proxy buffering so large CSV exports stream row-by-row
    response["X-Accel-Buffering"] = "no"
    return response

"""Explicit audit service with JSON diff generation, secret redaction, and contextvars trace.

Strictly zero HttpRequest coupling (ADR-007 & ADR-009): request metadata (ip, ua, request_id)
is read transparently from apps.core.context.get_request_context().
"""

import datetime
import decimal
import uuid
from collections.abc import Iterable
from typing import Any

from django.db import models

from apps.audit.models import AuditLog
from apps.core.context import get_request_context

AUDIT_REDACTED = "••••••"
_SENSITIVE_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "private_key",
    "credential",
)


def _is_sensitive_field(field_name: str, extra_redact: set[str]) -> bool:
    lowered = field_name.lower()
    if field_name in extra_redact or lowered in extra_redact:
        return True
    return any(fragment in lowered for fragment in _SENSITIVE_FRAGMENTS)


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, datetime.datetime | datetime.date):
        return value.isoformat()
    if isinstance(value, uuid.UUID | decimal.Decimal):
        return str(value)
    if isinstance(value, models.Model):
        return str(value)
    if isinstance(value, list | tuple | set | frozenset):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    return str(value)


def _redact_if_needed(field_name: str, value: Any, extra_redact: set[str]) -> Any:
    if _is_sensitive_field(field_name, extra_redact):
        return AUDIT_REDACTED if value not in (None, "") else ""
    return _json_safe(value)


def sanitize_changes(
    changes: dict[str, Any] | None,
    *,
    redact_fields: Iterable[str] = (),
) -> dict[str, Any]:
    """Recursively sanitize and redact sensitive keys inside an audit changes payload."""
    if not changes:
        return {}
    extra = {f.lower() for f in redact_fields} | set(redact_fields)
    sanitized: dict[str, Any] = {}
    for key, val in changes.items():
        if isinstance(val, dict) and set(val.keys()) <= {"old", "new"}:
            sanitized[str(key)] = {
                side: _redact_if_needed(str(key), side_val, extra) for side, side_val in val.items()
            }
        else:
            sanitized[str(key)] = _redact_if_needed(str(key), val, extra)
    return sanitized


def build_changes_diff(
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    *,
    redact_fields: Iterable[str] = (),
) -> dict[str, dict[str, Any]]:
    """Build a compact `{field: {'old': ..., 'new': ...}}` diff with secret redaction."""
    old_map = before or {}
    new_map = after or {}
    extra = {f.lower() for f in redact_fields} | set(redact_fields)

    diff: dict[str, dict[str, Any]] = {}
    for key in sorted(set(old_map.keys()) | set(new_map.keys())):
        old_val = old_map.get(key)
        new_val = new_map.get(key)
        if old_val == new_val:
            continue
        diff[str(key)] = {
            "old": _redact_if_needed(str(key), old_val, extra),
            "new": _redact_if_needed(str(key), new_val, extra),
        }
    return diff


def record_audit(
    *,
    actor: Any = None,
    action: str,
    target: Any = None,
    target_model: str = "",
    target_id: str = "",
    target_repr: str = "",
    changes: dict[str, Any] | None = None,
    redact_fields: Iterable[str] = (),
) -> AuditLog:
    """Explicitly persist an AuditLog entry enriched with contextvars metadata."""
    resolved_actor = actor if getattr(actor, "pk", None) else None
    actor_username = getattr(actor, "username", "") if actor is not None else ""

    if target is not None:
        if not target_model and isinstance(target, models.Model):
            target_model = f"{target._meta.app_label}.{target._meta.model_name}"
        if not target_id and getattr(target, "pk", None) is not None:
            target_id = str(target.pk)
        if not target_repr:
            target_repr = str(target)[:255]

    ctx = get_request_context()
    ip_address = ctx.client_ip if ctx and ctx.client_ip else None
    user_agent = ctx.user_agent[:512] if ctx and ctx.user_agent else ""
    request_id = ctx.request_id[:64] if ctx and ctx.request_id else ""

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_username=actor_username[:150],
        action=action[:64],
        target_model=target_model[:128],
        target_id=str(target_id)[:64],
        target_repr=target_repr[:255],
        changes=sanitize_changes(changes, redact_fields=redact_fields),
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
    )

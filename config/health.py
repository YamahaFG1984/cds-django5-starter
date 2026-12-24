"""Healthcheck endpoints for container orchestrators and uptime monitors.

- /healthz: Liveness probe (process is alive; zero external dependencies).
- /readyz:  Readiness probe (verifies PostgreSQL and Redis connectivity with safe errors).
"""

import logging
import uuid

from django.core.cache import caches
from django.db import connections
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@require_GET
@never_cache
def healthz(request: HttpRequest) -> JsonResponse:
    """Process liveness probe."""
    return JsonResponse({"status": "ok"})


@require_GET
@never_cache
def readyz(request: HttpRequest) -> JsonResponse:
    """Infrastructure readiness probe for PostgreSQL and Redis."""
    checks: dict[str, str] = {}

    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        checks["database"] = "ok"
    except Exception:
        logger.exception("Readiness probe failed: database check")
        checks["database"] = "error"

    probe_key = f"healthz:ready:{uuid.uuid4().hex}"
    try:
        cache = caches["default"]
        cache.set(probe_key, "1", timeout=5)
        ok = cache.get(probe_key) == "1"
        cache.delete(probe_key)
        checks["cache"] = "ok" if ok else "error"
    except Exception:
        logger.exception("Readiness probe failed: cache check")
        checks["cache"] = "error"

    all_ok = all(status == "ok" for status in checks.values())
    return JsonResponse(
        {"status": "ready" if all_ok else "degraded", "checks": checks},
        status=200 if all_ok else 503,
    )

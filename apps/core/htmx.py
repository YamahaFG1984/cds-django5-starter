"""HAT protocol helpers and HTMX-aware error degradation middleware."""

import json
import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext as _

from apps.core.context import get_request_context

logger = logging.getLogger(__name__)


def is_htmx_request(request: HttpRequest) -> bool:
    """Return True when the incoming request originates from HTMX."""
    htmx = getattr(request, "htmx", None)
    if htmx is not None:
        return bool(htmx)
    return request.headers.get("HX-Request") == "true"


def add_hx_trigger(
    response: HttpResponse,
    event_name: str,
    payload: Any = True,
) -> HttpResponse:
    """Attach or merge an event into the response's HX-Trigger JSON header."""
    existing = response.headers.get("HX-Trigger")
    events: dict[str, Any] = {}
    if existing:
        try:
            parsed = json.loads(existing)
            if isinstance(parsed, dict):
                events.update(parsed)
            else:
                events[str(parsed)] = True
        except json.JSONDecodeError:
            for name in existing.split(","):
                stripped = name.strip()
                if stripped:
                    events[stripped] = True
    events[event_name] = payload
    # HTTP headers must remain ASCII so Django does not RFC-2047 encode HX-Trigger;
    # browsers' JSON.parse() transparently decodes \uXXXX escapes back to UTF-8 text.
    response["HX-Trigger"] = json.dumps(events, ensure_ascii=True)
    return response


def toast_response(
    response: HttpResponse,
    message: str,
    *,
    level: str = "info",
) -> HttpResponse:
    """Attach a standardized showToast event to an HTTP response."""
    return add_hx_trigger(response, "showToast", {"level": level, "message": str(message)})


def htmx_redirect(url: str) -> HttpResponse:
    """Return a 204 response instructing HTMX to perform a full-page redirect."""
    response = HttpResponse(status=204)
    response["HX-Redirect"] = url
    return response


def htmx_error_response(
    message: str,
    *,
    status: int = 403,
    level: str = "error",
) -> HttpResponse:
    """Return an error response that preserves the current partial DOM target."""
    response = HttpResponse(status=status)
    response["HX-Reswap"] = "none"
    return toast_response(response, message, level=level)


class HTMXErrorHandlingMiddleware:
    """Prevent full HTML error/login pages from corrupting HTMX partial swap targets.

    - 302 redirect to LOGIN_URL on HTMX -> 204 + HX-Redirect
    - 403 / PermissionDenied on HTMX    -> 403 + HX-Reswap: none + HX-Trigger: showToast
    - Unhandled 500 on HTMX (prod)      -> 500 + HX-Reswap: none + HX-Trigger: showToast(request_id)
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if not is_htmx_request(request):
            return response

        # Intercept unauthenticated redirects to LOGIN_URL -> full-page HX-Redirect
        if response.status_code in (301, 302):
            location = response.headers.get("Location", "")
            login_url = str(getattr(settings, "LOGIN_URL", "/accounts/login/"))
            if location and login_url and location.startswith(login_url):
                return htmx_redirect(location)

        # Ensure 403 responses from views/mixins never swap full 403 HTML into partial DOM
        if response.status_code == 403 and "HX-Trigger" not in response.headers:
            return htmx_error_response(_("您没有执行该操作的权限"), status=403)

        return response

    def process_exception(self, request: HttpRequest, exception: Exception) -> HttpResponse | None:
        if not is_htmx_request(request):
            return None

        if isinstance(exception, PermissionDenied):
            detail = str(exception) or _("您没有执行该操作的权限")
            return htmx_error_response(detail, status=403)

        if not settings.DEBUG:
            ctx = get_request_context()
            rid = ctx.request_id if ctx else getattr(request, "request_id", "-")
            logger.exception("Unhandled HTMX exception [request_id=%s]", rid)
            return htmx_error_response(
                _("服务器处理失败，请稍后重试（请求编号：%(rid)s）") % {"rid": rid},
                status=500,
            )

        return None

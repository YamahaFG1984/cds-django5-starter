"""Contextvars-based request context for structured logging and explicit audit services."""

import re
import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass

from django.conf import settings
from django.http import HttpRequest, HttpResponse

REQUEST_ID_HEADER = "X-Request-ID"
_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@dataclass(frozen=True, slots=True)
class RequestContextData:
    """Immutable metadata captured per HTTP request (or background job)."""

    request_id: str
    client_ip: str = ""
    user_agent: str = ""


_request_context: ContextVar[RequestContextData | None] = ContextVar(
    "cds_request_context",
    default=None,
)


def get_request_context() -> RequestContextData | None:
    """Return the active request context, or None outside a request/job."""
    return _request_context.get()


def set_request_context(ctx: RequestContextData) -> Token[RequestContextData | None]:
    """Bind a RequestContextData instance to the current execution context."""
    return _request_context.set(ctx)


def reset_request_context(token: Token[RequestContextData | None]) -> None:
    """Restore the previous contextvars state."""
    _request_context.reset(token)


def extract_client_ip(request: HttpRequest) -> str:
    """Extract the client IP safely respecting TRUSTED_PROXY_COUNT to prevent header spoofing.

    - TRUSTED_PROXY_COUNT <= 0: direct exposure; ignore proxy headers, use REMOTE_ADDR.
    - TRUSTED_PROXY_COUNT == 1: single Nginx proxy; prefer Nginx-overwritten X-Real-IP,
      else take the rightmost entry of X-Forwarded-For appended by Nginx.
    - TRUSTED_PROXY_COUNT > 1: multi-hop proxies (e.g. CDN -> Nginx); take
      X-Forwarded-For[-TRUSTED_PROXY_COUNT] from the right.
    """
    trusted_proxies = int(getattr(settings, "TRUSTED_PROXY_COUNT", 0))
    if trusted_proxies > 0:
        if trusted_proxies == 1:
            real_ip = (request.META.get("HTTP_X_REAL_IP") or "").strip()
            if real_ip:
                return real_ip[:64]

        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            ips = [part.strip() for part in forwarded.split(",") if part.strip()]
            if ips:
                idx = max(0, len(ips) - trusted_proxies)
                return ips[idx][:64]

    return str(request.META.get("REMOTE_ADDR", ""))[:64]


def resolve_request_id(request: HttpRequest) -> str:
    """Accept a sanitized incoming X-Request-ID or generate a fresh UUID4 hex."""
    incoming = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
    if incoming and _SAFE_REQUEST_ID_RE.match(incoming):
        return incoming
    return uuid.uuid4().hex


class RequestContextMiddleware:
    """Populate request contextvars for the request lifecycle and guarantee cleanup."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request_id = resolve_request_id(request)
        ctx = RequestContextData(
            request_id=request_id,
            client_ip=extract_client_ip(request),
            user_agent=str(request.META.get("HTTP_USER_AGENT", ""))[:512],
        )
        request.request_id = request_id  # type: ignore[attr-defined]
        token = set_request_context(ctx)
        try:
            response = self.get_response(request)
        finally:
            reset_request_context(token)

        response[REQUEST_ID_HEADER] = request_id
        return response

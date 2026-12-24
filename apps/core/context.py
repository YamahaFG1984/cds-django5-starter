"""Contextvars-based request context for structured logging and explicit audit services."""

import re
import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass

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
    """Extract the client IP address from X-Forwarded-For or REMOTE_ADDR."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip[:64]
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

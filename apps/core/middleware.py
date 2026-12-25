"""Server-side HTTP cache-control middleware preventing stale CSS/JS & HTML caching."""

from django.conf import settings
from django.http import HttpRequest, HttpResponse


class CacheControlMiddleware:
    """Enforce cache headers so clients never get stuck on stale CSS/JS after releases.

    - Dynamic HTML responses without an explicit `Cache-Control` header get
      `private, no-cache, must-revalidate` so browsers and reverse proxies always
      fetch fresh HTML pointing to current WhiteNoise content-hashed CSS/JS URLs.
    - In local DEBUG mode (`DEBUG=True`), `/static/` responses get `no-store` so
      CSS/JS edits appear immediately on a normal refresh without Cmd+Shift+R.
      In production (`DEBUG=False`), WhiteNoise serves content-hashed `/static/`
      files with `immutable` long-term caching untouched.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)

        static_url = str(getattr(settings, "STATIC_URL", "/static/"))
        if settings.DEBUG and static_url and request.path.startswith(static_url):
            response["Cache-Control"] = "no-store"
            return response

        content_type = response.headers.get("Content-Type", "").lower()
        if content_type.startswith("text/html") and "Cache-Control" not in response.headers:
            response["Cache-Control"] = "private, no-cache, must-revalidate"

        return response

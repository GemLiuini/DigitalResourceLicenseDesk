import logging
import sqlite3

from django.contrib.auth import logout
from django.db import OperationalError
from django.http import HttpResponse, JsonResponse
from django.utils.cache import add_never_cache_headers
from django.utils.deprecation import MiddlewareMixin

from .context import demo_enabled


class DemoSessionGuard:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.session.get("demo_login") and not demo_enabled(request):
            logout(request)
        return self.get_response(request)


class PrivateResponses:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response: HttpResponse = self.get_response(request)
        add_never_cache_headers(response)
        response["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
        )
        response["Permissions-Policy"] = "microphone=(), camera=(), geolocation=()"
        return response


class DatabaseBusy(MiddlewareMixin):
    """Handle only SQLite contention after the view transaction has unwound."""

    def process_exception(self, request, exception):
        if not isinstance(exception, OperationalError):
            return None
        code = getattr(exception.__cause__, "sqlite_errorcode", None)
        # Extended result codes store the primary SQLite error in the low byte.
        if code is None or (code & 0xFF) not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return None
        logging.getLogger(__name__).warning("SQLite busy, request deferred")
        if request.path.startswith("/api/"):
            response = JsonResponse({"error": "temporarily_unavailable"}, status=503)
        else:
            # Rendering the normal navigation would query the busy database again.
            response = HttpResponse(
                '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                "<title>LicenseDesk · 服务繁忙</title><main><h1>服务繁忙</h1>"
                '<p>请稍后刷新页面，确认当前状态后再重试。</p><a href="/">返回资源大厅</a></main></html>',
                status=503,
            )
        response["Retry-After"] = "3"
        return response

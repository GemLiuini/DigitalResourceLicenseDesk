from django.contrib.auth import logout
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers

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

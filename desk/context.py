from django.conf import settings

from .models import DemoAccount


def demo_enabled(request):
    return settings.DEMO and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}


def navigation(request):
    me = request.user
    demo = demo_enabled(request)
    context = {
        "is_demo": demo,
        "offer_minutes": settings.OFFER_MINUTES,
        "unread": me.notices.filter(read_at=None).count() if me.is_authenticated else 0,
    }
    if demo:
        context["demo_accounts"] = (
            DemoAccount.objects.select_related("user").filter(user__is_active=True).order_by("id")
        )
    return context

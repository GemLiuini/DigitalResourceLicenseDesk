from functools import wraps
from urllib.parse import urlsplit

from django.contrib import messages
from django.contrib.auth import login as sign_in
from django.contrib.auth import logout as sign_out
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import queries, services
from .context import demo_enabled
from .forms import LoginForm, RegisterForm
from .models import Bookmark, DemoAccount, Resource, Seat
from .policy import Refusal


def csrf_error(request, reason=""):
    return render(
        request,
        "error.html",
        {"code": 403, "reason": "登录状态已改变，请刷新页面后重试。"},
        status=403,
    )


def _destination(request, default):
    target = request.POST.get("next") or request.GET.get("next", "")
    if (
        target.startswith("/")
        and url_has_allowed_host_and_scheme(target, {request.get_host()})
        and urlsplit(target).path not in ("/login/", "/register/", "/logout/")
    ):
        return target
    return reverse(default)


def reader_only(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


def login_success(request, user):
    sign_in(request, user)
    messages.success(request, f"欢迎，{user.first_name or user.username}")
    if user.is_staff:
        return redirect("manage")
    return redirect(_destination(request, "home"))


@require_http_methods(["GET", "POST"])
def login(request):
    form = LoginForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        key = "login-" + request.META.get("REMOTE_ADDR", "")
        attempts = cache.get(key, 0)
        if attempts >= 12:
            form.add_error(None, "登录尝试过于频繁，请一分钟后再试。")
        elif form.is_valid():
            cache.delete(key)
            return login_success(request, form.user)
        else:
            cache.set(key, attempts + 1, 60)
    return render(
        request, "auth.html", {"form": form, "next_target": _destination(request, "home")}
    )


@require_POST
def demo_login(request, code):
    if not demo_enabled(request):
        raise Http404
    account = get_object_or_404(
        DemoAccount.objects.select_related("user"), code=code, user__is_active=True
    )
    if account.user.has_usable_password():
        raise PermissionDenied
    return login_success(request, account.user)


@require_http_methods(["GET", "POST"])
def register(request):
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error("username", "账号已被使用，请更换。")
        else:
            return login_success(request, user)
    return render(
        request,
        "auth.html",
        {"form": form, "register": True, "next_target": _destination(request, "home")},
    )


@require_POST
def logout(request):
    sign_out(request)
    return redirect("home")


@require_GET
def home(request, favorites=False):
    rows = services.inventory(request.user)
    if favorites:
        rows = [r for r in rows if r.starred]
    total = len(rows)
    rows, filters = queries.search(rows, request.GET)
    return render(
        request,
        "catalog.html",
        {
            **filters,
            "favorites": favorites,
            "total": total,
            "page": queries.page_of(rows, request),
            "section": "favorites" if favorites else "home",
        },
    )


@require_GET
def detail(request, pk):
    resource = queries.one(pk, request.user)
    fragment = request.headers.get("X-Fragment") == "details"
    return render(
        request,
        "desk/details.html" if fragment else "detail.html",
        {
            "r": resource,
            "section": "home",
            "return_url": _destination(request, "home") if fragment else request.path,
        },
    )


@require_GET
def api_availability(request, pk):
    try:
        r = queries.one(pk)
    except Http404:
        return JsonResponse({"error": "not_found"}, status=404)
    return JsonResponse(queries.availability(r))


@reader_only
@require_POST
def bookmark(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    if request.POST.get("save") == "1":
        Bookmark.objects.get_or_create(resource=resource, user=request.user)
        msg = "已收藏"
    else:
        Bookmark.objects.filter(resource=resource, user=request.user).delete()
        msg = "已取消收藏"
    if request.headers.get("X-Fragment") == "bookmark":
        return JsonResponse({"saved": request.POST.get("save") == "1", "message": msg})
    messages.success(request, msg)
    return redirect(_destination(request, "home"))


@reader_only
@require_GET
def seats(request):
    rows = services.inventory(request.user)
    live = sorted((r for r in rows if r.seat), key=lambda r: r.seat.expires_at)
    waiting = sorted(
        (r for r in rows if r.entry), key=lambda r: (not r.entry.hold_until, r.entry.joined_at)
    )
    history = (
        request.user.seats.exclude(ended_at=None)
        .select_related("resource")
        .order_by("-ended_at", "-pk")
    )
    tab = request.GET.get("tab", "active")
    if tab not in {"active", "waiting", "history"}:
        tab = "active"
    return render(
        request,
        "seats.html",
        {
            "section": "seats",
            "tab": tab,
            "live": live,
            "waiting": waiting,
            "page": queries.page_of(history, request),
        },
    )


@reader_only
@require_POST
def action(request, pk, operation):
    default = "home"
    try:
        if operation == "acquire":
            seat, created = services.acquire(request.user, pk)
            messages.success(
                request, "已获得席位，现在可以阅读。" if created else "你已持有这个席位。"
            )
            return redirect("reader", pk=seat.pk)
        if operation == "release":
            changed = services.release(request.user, pk)
            messages.success(request, "席位已释放" if changed else "本次访问已经结束")
            default = "seats"
        elif operation == "wait":
            _, created = services.join_waitlist(request.user, pk)
            messages.success(
                request,
                "已加入候补，有空位时会收到站内通知。" if created else "你已在候补队列中。",
            )
        elif operation == "cancel":
            changed = services.cancel_wait(request.user, pk)
            messages.success(request, "已取消候补" if changed else "该候补已经结束")
    except Refusal as exc:
        messages.error(request, exc.message)
    return redirect(_destination(request, default))


def _live_seat(request, pk):
    now = services.sweep()
    return (
        Seat.objects.select_related("resource")
        .filter(
            pk=pk,
            user=request.user,
            ended_at=None,
            expires_at__gt=now,
            resource__paused=False,
            resource__valid_from__lte=now,
            resource__valid_until__gt=now,
        )
        .first()
    )


@reader_only
@require_GET
def reader(request, pk):
    seat = _live_seat(request, pk)
    if not seat:
        return render(
            request,
            "error.html",
            {"code": 403, "reason": "没有有效的访问席位。请回到资源大厅重新申请。"},
            status=403,
        )
    return render(request, "reader.html", {"section": "seats", "seat": seat, "r": seat.resource})


@require_GET
def validate_seat(request, pk):
    if not request.user.is_authenticated or request.user.is_staff:
        return JsonResponse({"active": False}, status=403)
    seat = _live_seat(request, pk)
    if not seat:
        return JsonResponse({"active": False}, status=403)
    return JsonResponse(
        {
            "active": True,
            "expires": int(seat.expires_at.timestamp()),
            "now": int(timezone.now().timestamp()),
        }
    )


@reader_only
@require_GET
def notifications(request):
    services.sweep()
    notices = request.user.notices.select_related("resource").all()
    return render(
        request,
        "notifications.html",
        {"section": "notices", "page": queries.page_of(notices, request)},
    )


@reader_only
@require_POST
def read_notices(request):
    request.user.notices.filter(read_at=None).update(read_at=timezone.now())
    messages.success(request, "已全部标为已读")
    return redirect("notifications")

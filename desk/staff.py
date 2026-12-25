"""Staff pages use the same transaction rules and capacity calculation as the catalog."""

import csv
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import queries, services
from .forms import RegisterForm, ResourceForm
from .models import Resource
from .policy import Refusal


def staff_only(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


@staff_only
@require_GET
def manage(request):
    all_rows = services.inventory()
    rows, filters = queries.search(all_rows, request.GET)
    return render(
        request,
        "manage.html",
        {
            **filters,
            "section": "manage",
            "totals": queries.totals(all_rows),
            "page": queries.page_of(rows, request),
        },
    )


@staff_only
@require_http_methods(["GET", "POST"])
def edit(request, pk=None):
    instance = get_object_or_404(Resource, pk=pk) if pk is not None else None
    form = ResourceForm(request.POST if request.method == "POST" else None, instance=instance)
    if request.method == "POST" and form.is_valid():
        try:
            services.save_resource(
                request.user,
                form.cleaned_data,
                resource_id=pk,
                version=form.cleaned_data.get("revision"),
            )
        except Refusal as exc:
            form.add_error(None, exc.message)
        except (IntegrityError, ValidationError):
            form.add_error(None, "无法保存，请核对资源名称、提供方和授权范围。")
        else:
            messages.success(request, "馆藏变更已保存" if pk else "已添加数字资源")
            return redirect("manage")
    return render(request, "edit.html", {"section": "manage", "form": form, "editing": bool(pk)})


@staff_only
@require_POST
def pause(request, pk):
    try:
        version = int(request.POST.get("revision", ""))
        resource = services.pause(request.user, pk, version)
    except ValueError:
        messages.error(request, "请选择有效的授权记录。")
    except Refusal as exc:
        messages.error(request, exc.message)
    else:
        messages.success(
            request, "授权已暂停，相关席位已收回" if resource.paused else "授权已恢复"
        )
    return redirect("manage")


@staff_only
@require_GET
def readers(request):
    services.sweep()
    q = request.GET.get("q", "").strip()[:60]
    rows = (
        User.objects.filter(is_staff=False, is_superuser=False)
        .select_related("reader_revision")
        .filter(Q(username__icontains=q) | Q(first_name__icontains=q))
        .annotate(
            active_count=Count("seats", filter=Q(seats__ended_at=None), distinct=True),
            waiting_count=Count("waits", filter=Q(waits__ended_at=None), distinct=True),
        )
        .order_by("-pk")
    )
    return render(
        request,
        "readers.html",
        {"section": "readers", "q": q, "page": queries.page_of(rows, request)},
    )


@staff_only
@require_http_methods(["GET", "POST"])
def add_reader(request):
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error("username", "账号已被使用，请更换。")
        else:
            messages.success(request, "已登记读者")
            return redirect("readers")
    return render(request, "add_reader.html", {"section": "readers", "form": form})


@staff_only
@require_POST
def toggle_reader(request, pk):
    target = request.POST.get("active")
    revision = request.POST.get("revision", "")
    if target not in ("0", "1") or not (
        revision.isascii() and revision.isdecimal() and len(revision) <= 10
    ):
        return HttpResponseBadRequest("读者状态参数无效，请刷新后重试。")
    try:
        user = services.set_reader_active(
            request.user, pk, active=target == "1", version=int(revision)
        )
    except Refusal as exc:
        messages.error(request, exc.message)
        return redirect("readers")
    messages.success(request, "读者已启用" if user.is_active else "账号已停用，席位与候补已清理")
    return redirect("readers")


@staff_only
@require_GET
def reports(request):
    return render(request, "reports.html", {"section": "reports", **queries.report_data()})


def safe_cell(value):
    # Text beginning with a formula operator must remain inert when opened in Excel.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@staff_only
@require_GET
def export(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="licensedesk-{timezone.localdate()}.csv"'
    )
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(
        [
            "资源编号",
            "资源名称",
            "类型",
            "授权状态",
            "许可上限",
            "使用中",
            "已预留",
            "剩余",
            "候补",
            "近7天申请成功数",
            "授权截止（北京时间）",
        ]
    )
    for r in queries.report_data()["rows"]:
        writer.writerow(
            [
                r.pk,
                safe_cell(r.title),
                r.get_kind_display(),
                r.status_text,
                r.capacity,
                r.used,
                r.reserved,
                r.available,
                r.waiting,
                r.issues,
                timezone.localtime(r.valid_until).isoformat(),
            ]
        )
    return response

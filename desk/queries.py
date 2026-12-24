"""Read models for catalog cards, capacity reports, and the privacy-safe API."""

from datetime import timedelta

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, OuterRef, Subquery
from django.db.models.functions import TruncDate
from django.http import Http404
from django.utils import timezone

from .models import Kind, Seat
from .policy import Status
from .services import inventory

STATUS_TEXT = {"open": "授权中", "expired": "已过期", "pending": "未生效", "paused": "已暂停"}


def one(resource_id, user=None):
    rows = inventory(user, resource_id)
    if not rows:
        raise Http404()
    return rows[0]


def availability(resource):
    return {
        "id": resource.id,
        "status": resource.status.value,
        "capacity": resource.capacity,
        "active": resource.used,
        "reserved": resource.reserved,
        "waiting": resource.waiting,
        "remaining": resource.available,
        "valid_from": resource.valid_from.isoformat(),
        "valid_until": resource.valid_until.isoformat(),
    }


def page_of(rows, request, per_page=12):
    return Paginator(rows, per_page).get_page(request.GET.get("page", "1")[:8])


def notices(user):
    # Only link a past offer to the same, still-open queue entry, even after a rejoin.
    pending = user.waits.filter(
        resource_id=OuterRef("resource_id"),
        joined_at__lte=OuterRef("created_at"),
        ended_at=None,
        hold_until__isnull=False,
    )
    return (
        user.notices.select_related("resource")
        .defer("resource__body")
        .annotate(offer_until=Subquery(pending.values("hold_until")[:1]))
    )


def search(rows, params):
    q = params.get("q", "").strip()[:100]
    kind = params.get("kind", "")
    sort = params.get("sort", "")
    only = params.get("free") == "1"
    state = params.get("state", "")
    if q:
        terms = q.casefold().split()
        rows = [
            r
            for r in rows
            if all(
                t in f"{r.title} {r.publisher} {r.subject} {r.get_kind_display()}".casefold()
                for t in terms
            )
        ]
    if kind in Kind.values:
        rows = [r for r in rows if r.kind == kind]
    if only:
        rows = [r for r in rows if r.available > 0 or (r.entry and r.entry.hold_until)]
    if state in STATUS_TEXT:
        rows = [r for r in rows if r.status == state]
    if sort == "available":
        rows.sort(key=lambda r: -r.available)
    elif sort == "new":
        rows.sort(key=lambda r: -r.id)
    elif sort == "duration":
        rows.sort(key=lambda r: -r.duration)
    return rows, {
        "q": q,
        "kind": kind,
        "kinds": Kind.choices,
        "sort": sort,
        "free": only,
        "state": state,
        "states": STATUS_TEXT,
    }


def totals(rows):
    current = [r for r in rows if r.status == Status.OPEN]
    return {
        "total": len(rows),
        "licensed": len(current),
        "inactive": len(rows) - len(current),
        "capacity": sum(r.capacity for r in current),
        "active": sum(r.used for r in current),
        "free": sum(r.available for r in current),
        "reserved": sum(r.reserved for r in current),
        "waiting": sum(r.waiting for r in current),
    }


@transaction.atomic
def report_data():
    rows = inventory()
    today = timezone.localdate()
    dates = [today - timedelta(days=i) for i in reversed(range(7))]
    qs = Seat.objects.filter(started_at__date__range=(dates[0], today))
    counts = dict(qs.values("resource_id").annotate(n=Count("pk")).values_list("resource_id", "n"))
    days = dict(
        qs.annotate(day=TruncDate("started_at"))
        .values("day")
        .annotate(n=Count("pk"))
        .values_list("day", "n")
    )
    for r in rows:
        r.issues = counts.get(r.pk, 0)
        r.status_text = STATUS_TEXT[r.status]
    rows.sort(key=lambda r: (-r.issues, -r.used, r.pk))
    return {
        "rows": rows,
        "totals": totals(rows),
        "days": [(d, days.get(d, 0)) for d in dates],
        "peak": max(days.values(), default=1),
        "issued": sum(counts.values()),
        "today": today,
    }

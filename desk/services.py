"""All changes to seat allocation run inside an IMMEDIATE SQLite transaction."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Notice, ReaderRevision, Resource, Seat, Wait
from .policy import LicensePolicy, Refusal


def _require_reader(user):
    if (
        not user.is_authenticated
        or user.is_staff
        or not User.objects.filter(pk=user.pk, is_active=True, is_staff=False).exists()
    ):
        raise Refusal("请使用有效的读者账号。", "reader_only", 403)


def _require_staff(user):
    if (
        not user.is_authenticated
        or not User.objects.filter(pk=user.pk, is_active=True, is_staff=True).exists()
    ):
        raise Refusal("需要馆员权限。", "staff_only", 403)


def _notify(record, event, message, now):
    Notice.objects.create(
        user_id=record.user_id,
        resource_id=record.resource_id,
        event=event,
        message=message,
        created_at=now,
    )


def _close_seat(seat, reason, now):
    seat.ended_at = seat.expires_at if reason == Seat.End.EXPIRE else now
    seat.reason = reason
    seat.save(update_fields=["reason", "ended_at"])
    if reason == Seat.End.EXPIRE:
        _notify(seat, "expiry", "本次访问已到期，席位已自动释放。", now)
    elif reason == Seat.End.REVOKE:
        _notify(seat, "revoked", "馆员已收回本次访问权限。", now)


def _close_wait(entry, reason, now):
    entry.ended_at = now
    entry.reason = reason
    entry.save(update_fields=["reason", "ended_at"])
    if reason == Wait.End.LAPSE:
        _notify(entry, "timeout", "优先领取时间已过，席位已让给下一位读者。", now)
    elif reason == Wait.End.REVOKE:
        _notify(entry, "closed", "此次候补已结束，请重新查看资源状态。", now)


def _counts(resource):
    used = resource.seats.filter(ended_at=None).count()
    reserved = resource.waits.filter(ended_at=None, hold_until__isnull=False).count()
    return used, reserved


def _promote(resource, now):
    """Protect FIFO offers from both a new applicant and a duplicate sweeper."""
    queue = resource.waits.filter(ended_at=None, hold_until=None)
    if not queue.exists():
        return
    free = LicensePolicy.for_resource(resource).availability(now, *_counts(resource))
    until = min(now + timedelta(minutes=settings.OFFER_MINUTES), resource.valid_until)
    for entry in list(queue[:free]):
        entry.hold_until = until
        entry.save(update_fields=["hold_until"])
        # Windows strftime may reject literals outside the system code page.
        deadline = "{0:%m} 月 {0:%d} 日 {0:%H:%M:%S}".format(timezone.localtime(until))
        _notify(entry, "offer", f"席位已为你保留，请在 {deadline} 前领取。", now)


def _sync(now):
    changed = set()
    for seat in list(Seat.objects.filter(ended_at=None, expires_at__lte=now)):
        _close_seat(seat, Seat.End.EXPIRE, now)
        changed.add(seat.resource_id)
    due = (
        Wait.objects.filter(ended_at=None)
        .filter(
            Q(hold_until__lte=now) | Q(resource__valid_until__lte=now) | Q(resource__paused=True)
        )
        .select_related("resource")
    )
    for entry in list(due):
        closed = entry.resource.paused or entry.resource.valid_until <= now
        _close_wait(entry, Wait.End.REVOKE if closed else Wait.End.LAPSE, now)
        changed.add(entry.resource_id)
    for resource in Resource.objects.filter(pk__in=changed):
        _promote(resource, now)


@transaction.atomic
def sweep():
    now = timezone.now()
    _sync(now)
    return now


@transaction.atomic
def live_seat(user, seat_id, *, include_content=False):
    """Authorize a read in the same snapshot used for expiry and license checks."""
    if not user.is_authenticated:
        return None
    now = timezone.now()
    _sync(now)
    query = Seat.objects.filter(
        pk=seat_id,
        user=user,
        user__is_active=True,
        user__is_staff=False,
        ended_at=None,
        started_at__lte=now,
        expires_at__gt=now,
        resource__paused=False,
        resource__valid_from__lte=now,
        resource__valid_until__gt=now,
    )
    if include_content:
        return query.select_related("resource").first()
    return query.only("expires_at").first()


@transaction.atomic
def acquire(user, resource_id):
    _require_reader(user)
    now = timezone.now()
    _sync(now)
    resource = get_object_or_404(Resource, pk=resource_id)
    policy = LicensePolicy.for_resource(resource)
    policy.require_open(now)
    live = Seat.objects.filter(user=user, resource=resource, ended_at=None).first()
    if live:
        return live, False
    offer = Wait.objects.filter(user=user, resource=resource, ended_at=None).first()
    until = policy.grant_until(now, *_counts(resource), owns_hold=bool(offer and offer.hold_until))
    if offer:
        _close_wait(offer, Wait.End.CLAIM, now)
    return Seat.objects.create(
        user=user, resource=resource, started_at=now, expires_at=until
    ), True


@transaction.atomic
def release(user, seat_id):
    _require_reader(user)
    now = timezone.now()
    _sync(now)
    seat = get_object_or_404(Seat.objects.select_related("resource"), pk=seat_id, user=user)
    if seat.ended_at is not None:
        return False
    _close_seat(seat, Seat.End.RETURN, now)
    _promote(seat.resource, now)
    return True


@transaction.atomic
def join_waitlist(user, resource_id):
    _require_reader(user)
    now = timezone.now()
    _sync(now)
    resource = get_object_or_404(Resource, pk=resource_id)
    policy = LicensePolicy.for_resource(resource)
    policy.require_open(now)
    if Seat.objects.filter(user=user, resource=resource, ended_at=None).exists():
        raise Refusal("你已获得此资源的席位。", "already_active")
    if policy.availability(now, *_counts(resource)):
        raise Refusal("现在已有空位，请直接申请席位。", "available")
    return Wait.objects.get_or_create(
        user=user, resource=resource, ended_at=None, defaults={"joined_at": now}
    )


@transaction.atomic
def cancel_wait(user, entry_id):
    _require_reader(user)
    now = timezone.now()
    _sync(now)
    entry = get_object_or_404(Wait.objects.select_related("resource"), user=user, pk=entry_id)
    if entry.ended_at is not None:
        return False
    _close_wait(entry, Wait.End.CANCEL, now)
    _promote(entry.resource, now)
    return True


def _close_all(resource, now):
    for seat in list(resource.seats.filter(ended_at=None)):
        _close_seat(seat, Seat.End.REVOKE, now)
    for entry in list(resource.waits.filter(ended_at=None)):
        _close_wait(entry, Wait.End.REVOKE, now)


def _check_version(resource, version):
    if resource.version != version:
        raise Refusal("馆藏数据已被更新，请刷新后重新编辑。", "conflict")


@transaction.atomic
def pause(user, resource_id, version):
    _require_staff(user)
    now = timezone.now()
    _sync(now)
    resource = get_object_or_404(Resource, pk=resource_id)
    _check_version(resource, version)
    resource.paused = not resource.paused
    if resource.paused:
        _close_all(resource, now)
    resource.version += 1
    resource.save(update_fields=["version", "paused"])
    return resource


@transaction.atomic
def save_resource(user, fields, *, resource_id=None, version=None):
    _require_staff(user)
    now = timezone.now()
    _sync(now)
    resource = Resource()
    if resource_id is not None:
        resource = get_object_or_404(Resource, pk=resource_id)
        _check_version(resource, version)
        resource.version += 1
    for key in (
        "title",
        "publisher",
        "subject",
        "kind",
        "summary",
        "body",
        "capacity",
        "duration",
        "valid_from",
        "valid_until",
        "cover",
    ):
        setattr(resource, key, fields[key])
    resource.full_clean()
    if resource_id is not None:
        used, reserved = _counts(resource)
        if resource.capacity < used + reserved:
            raise Refusal(
                f"已有 {used} 个使用中席位和 {reserved} 个预留席位，不能将上限调至更低。",
                "too_small",
            )
        if (used or reserved or resource.waits.filter(ended_at=None).exists()) and (
            resource.valid_from > now or resource.valid_until <= now
        ):
            raise Refusal("有读者在使用或候补，请先暂停授权，再更改有效期。", "busy")
        resource.seats.filter(ended_at=None, expires_at__gt=resource.valid_until).update(
            expires_at=resource.valid_until
        )
        resource.waits.filter(ended_at=None, hold_until__gt=resource.valid_until).update(
            hold_until=resource.valid_until
        )
    resource.save()
    if resource_id:
        _promote(resource, now)
    return resource


@transaction.atomic
def set_reader_active(staff, user_id, *, active: bool, version: int):
    _require_staff(staff)
    user = get_object_or_404(User, pk=user_id, is_staff=False, is_superuser=False)
    if user.is_active == active:
        return user
    revision, _ = ReaderRevision.objects.get_or_create(user=user)
    if revision.version != version:
        raise Refusal("读者状态已更新，请刷新后再操作。", "stale")
    now = timezone.now()
    _sync(now)
    revision.version += 1
    revision.save(update_fields=["version"])
    user.is_active = active
    user.save(update_fields=["is_active"])
    if not user.is_active:
        changed = set()
        for record in list(user.waits.filter(ended_at=None)):
            changed.add(record.resource_id)
            _close_wait(record, Wait.End.REVOKE, now)
        for seat in list(user.seats.filter(ended_at=None)):
            changed.add(seat.resource_id)
            _close_seat(seat, Seat.End.REVOKE, now)
        for resource in Resource.objects.filter(pk__in=changed):
            _promote(resource, now)
    return user


def _tally(model, ids, **where):
    return dict(
        model.objects.filter(resource_id__in=ids, ended_at=None, **where)
        .values("resource_id")
        .annotate(total=Count("id"))
        .values_list("resource_id", "total")
    )


@transaction.atomic
def inventory(user=None, resource_id=None):
    """Read usage and reservations from a single consistent database snapshot."""
    now = timezone.now()
    _sync(now)
    qs = Resource.objects.defer("body")
    resources = list(qs if resource_id is None else qs.filter(pk=resource_id))
    ids = [r.id for r in resources]
    used = _tally(Seat, ids)
    reserved = _tally(Wait, ids, hold_until__isnull=False)
    waiting = _tally(Wait, ids, hold_until__isnull=True)
    live, queue, stars = {}, {}, set()
    if user and user.is_authenticated and not user.is_staff:
        live = {s.resource_id: s for s in user.seats.filter(ended_at=None)}
        queue = {w.resource_id: w for w in user.waits.filter(ended_at=None)}
        stars = set(user.bookmarks.values_list("resource_id", flat=True))
    for r in resources:
        policy = LicensePolicy.for_resource(r)
        r.status = policy.status(now)
        r.used = used.get(r.pk, 0)
        r.reserved = reserved.get(r.pk, 0)
        r.waiting = waiting.get(r.pk, 0)
        r.available = policy.availability(now, r.used, r.reserved)
        r.seat = live.get(r.pk)
        r.entry = queue.get(r.pk)
        r.starred = r.pk in stars
        r.position = 0
        if r.entry and not r.entry.hold_until:
            r.position = (
                1 + r.waits.filter(ended_at=None, hold_until=None, pk__lt=r.entry.pk).count()
            )
    return resources

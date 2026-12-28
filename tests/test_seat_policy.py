from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import IntegrityError, connections, transaction
from django.http import Http404
from django.utils import timezone

from desk import services as svc
from desk.models import Notice, Seat, Wait
from desk.policy import LicensePolicy, Refusal, Status


@pytest.mark.parametrize(
    ("offset", "expected"),
    [(-1, Status.PENDING), (0, Status.OPEN), (59, Status.OPEN), (60, Status.EXPIRED)],
)
def test_half_open_license(offset, expected):
    start = timezone.now()
    policy = LicensePolicy(start, start + timedelta(seconds=60), 1, 5)
    assert policy.status(start + timedelta(seconds=offset)) == expected


def test_repeated_request_and_repeated_return(resource, readers):
    reader = readers[0]
    seat, created = svc.acquire(reader, resource.pk)
    assert created
    assert svc.acquire(reader, resource.pk) == (seat, False)
    assert svc.inventory()[0].available == 0
    with pytest.raises(Refusal, match="已满"):
        svc.acquire(readers[1], resource.pk)
    assert Seat.objects.count() == 1
    with pytest.raises(Http404):
        svc.release(readers[1], seat.pk)
    assert svc.release(reader, seat.pk)
    assert not svc.release(reader, seat.pk)
    assert svc.inventory()[0].available == 1


def test_session_expires_exactly_at_license_end(clock, resource, readers):
    resource.valid_until = clock.now + timedelta(seconds=10)
    resource.save()
    s, _ = svc.acquire(readers[0], resource.pk)
    assert s.expires_at == resource.valid_until
    svc.join_waitlist(readers[1], resource.pk)
    clock.now = resource.valid_until
    r = svc.inventory()[0]
    assert (r.used, r.available, r.waiting, r.reserved) == (0, 0, 0, 0)
    assert Seat.objects.get().reason == Seat.End.EXPIRE
    assert Wait.objects.get().reason == Wait.End.REVOKE
    with pytest.raises(Refusal, match="过期"):
        svc.acquire(readers[1], resource.pk)
    assert Seat.objects.count() == 1


def test_early_request_and_future_activation(clock, resource, readers):
    clock.now = resource.valid_from - timedelta(seconds=1)
    with pytest.raises(Refusal, match="尚未"):
        svc.acquire(readers[0], resource.pk)
    assert svc.inventory()[0].available == 0
    clock.now = resource.valid_from
    assert svc.acquire(readers[0], resource.pk)[1]


def test_reservation_is_fifo_private_and_cannot_be_taken(resource, readers, clock):
    a, b, c, d, _ = readers
    seat, _ = svc.acquire(a, resource.pk)
    entry, created = svc.join_waitlist(b, resource.pk)
    assert created and svc.join_waitlist(b, resource.pk) == (entry, False)
    svc.join_waitlist(c, resource.pk)
    assert svc.inventory(c)[0].position == 2
    assert svc.release(a, seat.pk)
    info = svc.inventory(c)[0]
    assert (info.reserved, info.available, info.waiting, info.position) == (1, 0, 1, 1)
    notice = b.notices.get()
    assert notice.event == "offer"
    deadline = timezone.localtime(Wait.objects.get(pk=entry.pk).hold_until)
    assert f"{deadline.month:02} 月 {deadline.day:02} 日 {deadline:%H:%M:%S}" in notice.message
    assert c.notices.count() == 0
    for other in (c, d):
        with pytest.raises(Refusal, match="已满"):
            svc.acquire(other, resource.pk)
    assert svc.acquire(b, resource.pk)[1]
    assert svc.inventory()[0].reserved == 0
    assert Wait.objects.get(pk=entry.pk).reason == Wait.End.CLAIM


def test_wait_cancel_and_expired_offer(resource, readers, clock):
    s, _ = svc.acquire(readers[0], resource.pk)
    entries = [svc.join_waitlist(u, resource.pk)[0] for u in readers[1:]]
    with pytest.raises(Http404):
        svc.cancel_wait(readers[3], entries[0].pk)
    clock.now = s.expires_at
    svc.sweep()
    svc.sweep()
    assert Notice.objects.filter(event="offer").count() == 1
    assert svc.cancel_wait(readers[1], entries[0].pk)
    assert not svc.cancel_wait(readers[1], entries[0].pk)
    assert svc.inventory(readers[2])[0].entry.hold_until is not None
    clock.now += timedelta(minutes=5)
    svc.sweep()
    assert Wait.objects.get(pk=entries[1].pk).reason == Wait.End.LAPSE
    assert svc.inventory(readers[3])[0].entry.hold_until is not None
    assert Notice.objects.filter(event="offer").count() == 3


def test_roll_back_on_storage_error(resource, readers, monkeypatch):
    s, _ = svc.acquire(readers[0], resource.pk)
    svc.join_waitlist(readers[1], resource.pk)
    svc.release(readers[0], s.pk)

    def fail(**kwargs):
        raise IntegrityError("simulated failure")

    monkeypatch.setattr(Seat.objects, "create", fail)
    with pytest.raises(IntegrityError):
        svc.acquire(readers[1], resource.pk)
    assert Seat.objects.filter(ended_at=None).count() == 0
    assert Wait.objects.filter(ended_at=None, hold_until__isnull=False).count() == 1


def test_schema_blocks_duplicate_active_seats(resource, readers):
    s, _ = svc.acquire(readers[0], resource.pk)
    s.pk = None
    with pytest.raises(IntegrityError), transaction.atomic():
        s.save()
    assert Seat.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_only_one_winner_across_independent_connections(readers, resource):
    barrier = Barrier(len(readers))

    def claim(reader):
        try:
            barrier.wait(timeout=5)
            svc.acquire(reader, resource.pk)
            return "success"
        except Refusal as exc:
            return exc.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(readers)) as executor:
        results = list(executor.map(claim, readers))
    assert results.count("success") == 1 and results.count("full") == len(readers) - 1
    connections.close_all()
    assert Seat.objects.filter(ended_at=None).count() == 1

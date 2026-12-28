from datetime import timedelta

import pytest
from django.forms import model_to_dict

from desk import services as svc
from desk.models import Resource, Seat
from desk.policy import Refusal


def test_immediate_staff_pause_revokes_content(client, resource, staff, readers):
    s, _ = svc.acquire(readers[0], resource.pk)
    svc.join_waitlist(readers[1], resource.pk)
    client.force_login(readers[0])
    assert resource.body in client.get(f"/read/{s.pk}/").content.decode()
    svc.pause(staff, resource.pk, 1)
    assert client.get(f"/api/seats/{s.pk}/").status_code == 403
    after = client.get(f"/read/{s.pk}/")
    assert after.status_code == 403 and resource.body not in after.content.decode()
    assert Seat.objects.get().reason == Seat.End.REVOKE
    assert resource.waits.filter(ended_at=None).count() == 0
    assert svc.inventory()[0].available == 0
    with pytest.raises(Refusal, match="暂停"):
        svc.acquire(readers[2], resource.pk)
    svc.pause(staff, resource.pk, 2)
    assert svc.inventory()[0].available == 1


def test_deactivate_reader_hands_off_a_vacancy(client, resource, readers, staff):
    s, _ = svc.acquire(readers[0], resource.pk)
    svc.join_waitlist(readers[1], resource.pk)
    client.force_login(readers[0])
    svc.set_reader_active(staff, readers[0].pk, active=False, version=0)
    assert client.get(f"/api/seats/{s.pk}/").status_code == 403
    with pytest.raises(Refusal):
        svc.acquire(readers[0], resource.pk)
    assert svc.inventory(readers[1])[0].entry.hold_until
    assert svc.acquire(readers[1], resource.pk)[1]


def test_capacity_and_version_controls(resource, staff, readers, clock):
    seat, _ = svc.acquire(readers[0], resource.pk)
    svc.join_waitlist(readers[1], resource.pk)

    def change(version, **data):
        current = model_to_dict(Resource.objects.get(pk=resource.pk))
        return svc.save_resource(
            staff, {**current, **data}, resource_id=resource.pk, version=version
        )

    change(1, capacity=2)
    assert svc.inventory()[0].reserved == 1
    with pytest.raises(Refusal, match="刷新"):
        change(1, capacity=9)
    with pytest.raises(Refusal, match="预留席位"):
        change(2, capacity=1)
    with pytest.raises(Refusal, match="暂停授权"):
        change(2, valid_from=clock.now + timedelta(minutes=1))
    until = clock.now + timedelta(minutes=2)
    change(2, valid_until=until)
    seat.refresh_from_db()
    assert seat.expires_at == until
    assert svc.inventory(readers[1])[0].entry.hold_until == until


def test_reader_cannot_change_privileged_state(client, readers, resource):
    client.force_login(readers[0])
    for url in (
        "/manage/",
        "/manage/readers/",
        "/manage/reports/",
        "/manage/new/",
        "/manage/reports/export/",
        f"/manage/{resource.pk}/edit/",
    ):
        assert client.get(url).status_code == 403
    assert client.post(f"/manage/{resource.pk}/pause/", {"revision": 1}).status_code == 403
    with pytest.raises(Refusal):
        svc.pause(readers[0], resource.pk, 1)
    assert not Resource.objects.get().paused

"""Reader state changes and temporary SQLite contention."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import OperationalError, connection, connections

from desk import services
from desk.middleware import DatabaseBusy
from desk.models import Notice, ReaderRevision, Seat


def test_duplicate_disable_and_stale_form(client, staff, readers, resource):
    user, other = readers[:2]
    seat, _ = services.acquire(user, resource.pk)
    services.join_waitlist(other, resource.pk)
    client.force_login(staff)
    url = f"/manage/readers/{user.pk}/toggle/"
    assert 'name="revision" value="0"' in client.get("/manage/readers/").content.decode()
    disable = {"active": "0", "revision": "0"}
    for _ in range(2):
        assert client.post(url, disable).status_code == 302
        user.refresh_from_db()
        assert not user.is_active
    assert Notice.objects.filter(user=other, event="offer").count() == 1
    assert Notice.objects.filter(user=user, event="revoked").count() == 1
    assert 'name="revision" value="1"' in client.get("/manage/readers/").content.decode()
    assert client.post(url, {"active": "1", "revision": "1"}).status_code == 302
    assert "读者状态已更新" in client.post(url, disable, follow=True).content.decode()
    user.refresh_from_db()
    seat.refresh_from_db()
    assert user.is_active and seat.reason == Seat.End.REVOKE
    assert user.reader_revision.version == 2


@pytest.mark.parametrize(
    "payload", [{}, {"active": "x", "revision": 0}, {"active": 0, "revision": "-1"}]
)
def test_invalid_state_does_not_revoke(client, staff, readers, payload):
    client.force_login(staff)
    assert client.post(f"/manage/readers/{readers[0].pk}/toggle/", payload).status_code == 400
    readers[0].refresh_from_db()
    assert readers[0].is_active


@pytest.mark.django_db(transaction=True)
def test_two_librarians_disable_once(staff, readers):
    gate = Barrier(2)

    def disable(_):
        try:
            gate.wait(timeout=5)
            return services.set_reader_active(
                staff, readers[0].pk, active=False, version=0
            ).is_active
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(disable, range(2))) == [False, False]
    assert ReaderRevision.objects.get().version == 1


@pytest.mark.django_db(transaction=True)
def test_locked_database_recovers(client, resource, readers):
    client.force_login(readers[0])
    with connection.cursor() as cursor:
        timeout = cursor.execute("PRAGMA busy_timeout").fetchone()[0]
        cursor.execute("PRAGMA busy_timeout=80")
    lock = sqlite3.connect(connection.settings_dict["NAME"])
    try:
        lock.execute("BEGIN IMMEDIATE")
        for path in ("/", f"/api/resources/{resource.pk}/availability/"):
            response = client.get(path)
            assert response.status_code == 503 and response["Retry-After"] == "3"
            if path.startswith("/api/"):
                assert response.json() == {"error": "temporarily_unavailable"}
            else:
                assert "稍后" in response.content.decode()
        assert client.post(f"/resources/{resource.pk}/acquire/").status_code == 503
    finally:
        lock.rollback()
        lock.close()
        with connection.cursor() as cursor:
            cursor.execute(f"PRAGMA busy_timeout={timeout}")
    assert not Seat.objects.exists()
    assert client.get("/").status_code == 200
    assert client.post(f"/resources/{resource.pk}/acquire/").status_code == 302
    assert Seat.objects.count() == 1


def test_other_db_failures_propagate(rf):
    handler = DatabaseBusy(lambda req: None)
    assert handler.process_exception(rf.get("/"), OperationalError("missing table")) is None

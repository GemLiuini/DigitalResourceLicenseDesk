import csv
from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from desk.models import Resource, Seat


@pytest.fixture
def librarian(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def catalog_entry(clock):
    local = timezone.localtime(clock.now)
    return {
        "title": "视觉设计基础",
        "publisher": "校内教学平台",
        "summary": "阅读纸张比例与版面密度的介绍",
        "kind": "course",
        "subject": "设计学",
        "cover": "form",
        "body": "仅在申请成功后显示的内容",
        "capacity": 5,
        "duration": 45,
        "valid_from": local.strftime("%Y-%m-%dT%H:%M"),
        "valid_until": (local + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
    }


def test_librarian_creates_updates_and_pauses_license(librarian, catalog_entry, clock):
    assert librarian.get("/manage/new/").status_code == 200
    assert librarian.post("/manage/new/", catalog_entry).url == "/manage/"
    item = Resource.objects.get()
    assert item.valid_from == clock.now
    assert item.title in librarian.get("/manage/").content.decode()
    assert librarian.post("/manage/new/", catalog_entry).context["form"].errors
    url = f"/manage/{item.pk}/"
    update = {**catalog_entry, "revision": 1, "capacity": 3}
    assert librarian.post(url + "edit/", update).url == "/manage/"
    assert "刷新" in librarian.post(url + "edit/", update).content.decode()
    item.refresh_from_db()
    assert item.capacity == 3 and item.version == 2
    for revision, paused in [("bad", False), (1, False), (2, True), (3, False)]:
        assert librarian.post(url + "pause/", {"revision": revision}).url == "/manage/"
        item.refresh_from_db()
        assert item.paused is paused
    assert librarian.post(f"/resources/{item.pk}/acquire/").status_code == 403


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("capacity", 0),
        ("capacity", 1000),
        ("duration", -1),
        ("duration", 1441),
        ("valid_from", "invalid"),
        ("valid_until", "2001-01-01T00:00"),
        ("cover", "invalid"),
        ("kind", "unknown"),
        ("title", " "),
        ("body", " "),
    ],
)
def test_invalid_licenses_are_not_saved(librarian, catalog_entry, field, value):
    response = librarian.post("/manage/new/", {**catalog_entry, field: value})
    assert field in response.context["form"].errors
    assert not Resource.objects.exists()


def test_reader_registration_preserves_staff_permissions(librarian, staff):
    password = "Test-Library-239"
    data = {
        "username": "reader_one",
        "display_name": "学员甲",
        "password": password,
        "confirm": password,
        "is_staff": "on",
    }
    assert librarian.post("/manage/readers/new/", data).url == "/manage/readers/"
    user = User.objects.get(username="reader_one")
    assert not user.is_staff
    result = librarian.get("/manage/readers/")
    assert "学员甲" in result.content.decode() and user.username not in result.content.decode()
    assert (
        librarian.post(
            f"/manage/readers/{staff.pk}/toggle/", {"active": "0", "revision": "0"}
        ).status_code
        == 404
    )
    for revision, state in enumerate((False, True)):
        assert (
            librarian.post(
                f"/manage/readers/{user.pk}/toggle/", {"active": int(state), "revision": revision}
            ).url
            == "/manage/readers/"
        )
        user.refresh_from_db()
        assert user.is_active is state


def test_reports_count_grants_not_visits_and_safe_csv(librarian, resource, readers, clock):
    resource.title = "=1+1"
    resource.save()
    for delta in (1, 9):
        t = clock.now - timedelta(days=delta)
        Seat.objects.create(
            resource=resource,
            user=readers[0],
            started_at=t,
            expires_at=t + timedelta(minutes=20),
            ended_at=t + timedelta(minutes=10),
            reason=Seat.End.RETURN,
        )
    dashboard = librarian.get("/manage/reports/")
    assert dashboard.context["issued"] == 1 and len(dashboard.context["days"]) == 7
    assert sum(n for _, n in dashboard.context["days"]) == 1
    export = librarian.get("/manage/reports/export/")
    assert "attachment" in export["Content-Disposition"]
    decoded = export.content.decode("utf-8-sig")
    assert resource.body not in decoded and readers[0].username not in decoded
    header, row = csv.reader(StringIO(decoded))
    assert row[1] == "'=1+1"
    assert row[header.index("近7天申请成功数")] == "1"

"""Exercise complete requests with independent browser sessions and a temporary database."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from desk.models import Bookmark, DemoAccount, Notice, Resource, Seat, Wait

pytestmark = pytest.mark.django_db


@pytest.fixture
def signup():
    return {
        "username": "Student_L",
        "display_name": "小路",
        "password": "PaperKites-29",
        "confirm": "PaperKites-29",
    }


def test_signup_password_login_and_safe_return(client, signup):
    url = "/seats/?tab=history"
    response = client.post("/register/", {**signup, "next": url, "is_staff": "1"})
    assert response.url == url
    user = User.objects.get(username="student_l")
    assert not user.is_staff and user.check_password(signup["password"])
    assert "小路" in client.get(url).content.decode()
    assert client.post("/logout/").url == "/"
    assert client.get(url).url.startswith("/login/")
    assert "账号已存在" in client.post("/register/", signup).content.decode()
    invalid = client.post("/login/", {**signup, "password": "wrong"})
    assert "账号或密码不正确" in invalid.content.decode()
    assert client.post("/login/", {**signup, "next": "//example.org/path"}).url == "/"
    assert client.get("/seats/").status_code == 200
    assert client.get("/logout/").status_code == 405


@pytest.mark.parametrize(
    ("field", "value"),
    [("username", "bad id"), ("confirm", "other"), ("display_name", " "), ("password", "123")],
)
def test_registration_rejects_bad_data(client, signup, field, value):
    assert client.post("/register/", {**signup, field: value}).context["form"].errors
    assert not User.objects.exists()


def test_throttle_does_not_check_password_while_limited(client, signup, monkeypatch):
    def unreachable(**kwargs):
        pytest.fail("authentication must stop during the cooldown")

    monkeypatch.setattr("desk.forms.authenticate", unreachable)
    cache.set("login-127.0.0.1", 12, 60)
    try:
        assert "过于频繁" in client.post("/login/", signup).content.decode()
    finally:
        cache.delete("login-127.0.0.1")


def test_demo_accounts_are_opt_in_and_local_only(client, settings):
    settings.DEMO = True
    call_command("seed_demo", verbosity=0)
    call_command("seed_demo", verbosity=0)
    assert DemoAccount.objects.count() == 4
    assert Resource.objects.count() == 12
    assert Resource.objects.filter(capacity=1, duration=1, seats__isnull=True).exists()
    assert "许老师" in client.get("/login/").content.decode()
    url = "/login/demo/lib/"
    assert client.get(url).status_code == 405
    assert client.post(url, REMOTE_ADDR="192.0.2.23").status_code == 404
    assert client.post(url).url == "/manage/"
    assert client.get("/manage/").status_code == 200
    settings.DEMO = False
    assert client.get("/manage/").url.startswith("/login/")
    assert client.post(url).status_code == 404
    assert "许老师" not in client.get("/login/").content.decode()


def test_seeding_never_overwrites_the_library(resource):
    with pytest.raises(CommandError):
        call_command("seed_demo")
    assert Resource.objects.get() == resource


def test_no_seat_no_text_and_anonymous_api_is_aggregate_only(client, resource, readers):
    base = f"/resources/{resource.pk}/"
    api = f"/api{base}availability/"
    for url in ["/", base, api]:
        response = client.get(url)
        assert response.status_code == 200
        assert "no-store" in response["Cache-Control"]
        assert resource.body not in response.content.decode()
    assert client.post(base + "acquire/").url.startswith("/login/")
    assert client.get("/api/seats/1/").status_code == 403
    client.force_login(readers[0])
    assert client.get(base + "acquire/").status_code == 405
    assert not Seat.objects.exists()
    client.post(base + "acquire/")
    row = Client().get(api).json()
    assert row.keys() == {
        "id",
        "status",
        "capacity",
        "active",
        "reserved",
        "waiting",
        "remaining",
        "valid_from",
        "valid_until",
    }
    assert row["remaining"] == 0 and row["active"] == 1 and row["status"] == "open"
    assert client.get("/api/resources/999999/availability/").json() == {"error": "not_found"}


def test_seat_expiry_invalidates_reading_and_refuses_stale_post(resource, readers, clock):
    owner, rival = Client(), Client()
    owner.force_login(readers[0])
    rival.force_login(readers[1])
    grant = f"/resources/{resource.pk}/acquire/"
    read_url = owner.post(grant).url
    seat = Seat.objects.get()
    check_url = f"/api/seats/{seat.pk}/"
    assert owner.post(grant).url == read_url
    assert owner.get(check_url).json()["active"]
    assert resource.body in owner.get(read_url).content.decode()
    assert rival.get(read_url).status_code == 403
    assert rival.get(check_url).json() == {"active": False}
    assert rival.post(f"/seats/{seat.pk}/release/").status_code == 404
    assert "席位已满" in rival.post(grant, follow=True).content.decode()
    assert Seat.objects.count() == 1
    clock.now = seat.expires_at
    assert owner.get(check_url).status_code == 403
    assert resource.body not in owner.get(read_url).content.decode()
    assert "已到期" in owner.get("/seats/?tab=history").content.decode()
    assert Notice.objects.get().event == "expiry"
    clock.now = resource.valid_until
    assert "许可证已过期" in rival.post(grant, follow=True).content.decode()
    assert Seat.objects.count() == 1
    assert not Seat.objects.filter(ended_at=None).exists()


def test_fifo_offer_claim_and_cancel_in_independent_sessions(resource, readers):
    a, b, c = Client(), Client(), Client()
    for session, user in zip((a, b, c), readers[:3], strict=True):
        session.force_login(user)
    path = f"/resources/{resource.pk}/"
    grant, wait = path + "acquire/", path + "wait/"
    assert "已有空位" in a.post(wait, follow=True).content.decode()
    a.post(grant)
    seat = Seat.objects.get()
    assert "已获得此资源" in a.post(wait, follow=True).content.decode()
    b.post(wait)
    assert "第 1 位" in b.get("/seats/?tab=waiting").content.decode()
    c.post(wait)
    queue = Wait.objects.get(user=readers[2])
    assert a.post(f"/seats/{seat.pk}/release/").url == "/seats/"
    assert "为你保留" in b.get("/notifications/").content.decode()
    assert "为你保留" not in c.get("/notifications/").content.decode()
    assert "领取席位" in b.get("/seats/?tab=waiting").content.decode()
    stats = c.get(f"/api{path}availability/").json()
    assert (stats["remaining"], stats["reserved"], stats["waiting"]) == (0, 1, 1)
    c.post(grant)
    assert not Seat.objects.filter(ended_at=None).exists()
    assert b.post("/notifications/read/").url == "/notifications/"
    assert not Notice.objects.filter(read_at=None).exists()
    assert b.post(grant).url.startswith("/read/")
    history = b.get("/notifications/").content.decode()
    assert "预留已结束" in history and "查看候补" not in history
    assert c.post(f"/wait/{queue.pk}/cancel/").status_code == 302
    assert not Wait.objects.filter(ended_at=None).exists()
    assert Seat.objects.get(ended_at=None).user == readers[1]


def test_catalog_search_filters_favorites_and_pagination(client, readers):
    # Readers are already in this database, so use a small independent catalog.
    from django.utils import timezone

    now = timezone.now()
    Resource.objects.bulk_create(
        [
            Resource(
                title=f"Math Lab {i}",
                publisher="校园出版社",
                kind="book",
                subject="数学",
                summary="公开简介",
                body="正文",
                capacity=i + 1,
                duration=10,
                valid_from=now,
                valid_until=now + timedelta(days=1),
            )
            for i in range(13)
        ]
    )
    client.force_login(readers[0])
    params = {"q": "数学 math", "free": 1, "kind": "book", "sort": "available"}
    response = client.get("/", params)
    page = response.context["page"]
    assert page.paginator.count == 13 and page[0].capacity == 13
    assert client.get("/", {**params, "page": 2}).context["page"][0].capacity == 1
    assert not client.get("/", {"kind": "journal"}).context["page"]
    assert "没有找到匹配" in client.get("/", {"q": "物理"}).content.decode()
    path = f"/resources/{page[0].pk}/bookmark/"
    for _ in range(2):
        assert client.post(path, {"save": 1}, HTTP_X_FRAGMENT="bookmark").json()["saved"]
    assert Bookmark.objects.count() == 1
    assert "Math Lab 12" in client.get("/favorites/").content.decode()
    client.post(path, {"save": 0})
    assert "还没有收藏" in client.get("/favorites/").content.decode()


@pytest.mark.parametrize("identifier", ["0", "-9", "unknown", str(2**63), "9" * 160])
def test_invalid_identifiers_do_not_resolve_to_create_or_access(client, staff, identifier):
    client.force_login(staff)
    assert client.get(f"/manage/{identifier}/edit/").status_code == 404
    assert client.get(f"/resources/{identifier}/").status_code == 404
    assert not Resource.objects.exists()


def test_requires_csrf_for_changes(resource, readers, settings):
    client = Client(enforce_csrf_checks=True)
    client.force_login(readers[0])
    grant = f"/resources/{resource.pk}/acquire/"
    assert client.post(grant).status_code == 403
    assert not Seat.objects.exists()
    client.get("/")
    token = client.cookies[settings.CSRF_COOKIE_NAME].value
    assert client.post(grant, {"csrfmiddlewaretoken": token}).url.startswith("/read/")

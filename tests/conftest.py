from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from desk.models import Resource


@pytest.fixture
def clock(monkeypatch):
    clock = SimpleNamespace(now=timezone.now().replace(microsecond=0, second=0))
    monkeypatch.setattr(timezone, "now", lambda: clock.now)
    return clock


@pytest.fixture
def readers(db):
    return [User.objects.create_user(f"reader_{i}", first_name=f"读者{i}") for i in range(5)]


@pytest.fixture
def staff(db):
    return User.objects.create_user("staff", is_staff=True, first_name="馆员")


@pytest.fixture
def resource(db, clock):
    return Resource.objects.create(
        title="一项资源",
        kind="book",
        publisher="校园出版社",
        subject="数学",
        summary="可以公开检索的简介",
        body="这段授权内容仅供阅读者访问。",
        capacity=1,
        duration=30,
        valid_from=clock.now - timedelta(hours=1),
        valid_until=clock.now + timedelta(hours=1),
    )

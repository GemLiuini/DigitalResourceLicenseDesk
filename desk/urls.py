from django.urls import path, register_converter

from . import staff, views


class RecordID:
    """Accept only positive integers that fit in SQLite's signed row ID."""

    regex = "[1-9][0-9]{0,18}"

    def to_python(self, value):
        number = int(value)
        if number > 2**63 - 1:
            raise ValueError
        return number

    def to_url(self, value):
        return str(self.to_python(value))


register_converter(RecordID, "record")

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login, name="login"),
    path("login/demo/<slug:code>/", views.demo_login, name="demo"),
    path("logout/", views.logout, name="logout"),
    path("register/", views.register, name="register"),
    path("resources/<record:pk>/", views.detail, name="detail"),
    path("resources/<record:pk>/acquire/", views.action, {"operation": "acquire"}, name="acquire"),
    path("resources/<record:pk>/wait/", views.action, {"operation": "wait"}, name="wait"),
    path("resources/<record:pk>/bookmark/", views.bookmark, name="bookmark"),
    path("wait/<record:pk>/cancel/", views.action, {"operation": "cancel"}, name="cancel"),
    path("seats/", views.seats, name="seats"),
    path("seats/<record:pk>/release/", views.action, {"operation": "release"}, name="release"),
    path("read/<record:pk>/", views.reader, name="reader"),
    path("favorites/", views.reader_only(views.home), {"favorites": True}, name="favorites"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.read_notices, name="read-notices"),
    path("api/resources/<record:pk>/availability/", views.api_availability, name="availability"),
    path("api/seats/<record:pk>/", views.validate_seat, name="validate-seat"),
    path("manage/", staff.manage, name="manage"),
    path("manage/new/", staff.edit, name="create"),
    path("manage/<record:pk>/edit/", staff.edit, name="edit"),
    path("manage/<record:pk>/pause/", staff.pause, name="pause"),
    path("manage/readers/", staff.readers, name="readers"),
    path("manage/readers/new/", staff.add_reader, name="new-reader"),
    path("manage/readers/<record:pk>/toggle/", staff.toggle_reader, name="toggle-reader"),
    path("manage/reports/", staff.reports, name="reports"),
    path("manage/reports/export/", staff.export, name="export"),
]

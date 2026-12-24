from django.urls import path

from . import staff, views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login, name="login"),
    path("login/demo/<slug:code>/", views.demo_login, name="demo"),
    path("logout/", views.logout, name="logout"),
    path("register/", views.register, name="register"),
    path("resources/<int:pk>/", views.detail, name="detail"),
    path("resources/<int:pk>/acquire/", views.action, {"operation": "acquire"}, name="acquire"),
    path("resources/<int:pk>/wait/", views.action, {"operation": "wait"}, name="wait"),
    path("resources/<int:pk>/bookmark/", views.bookmark, name="bookmark"),
    path("wait/<int:pk>/cancel/", views.action, {"operation": "cancel"}, name="cancel"),
    path("seats/", views.seats, name="seats"),
    path("seats/<int:pk>/release/", views.action, {"operation": "release"}, name="release"),
    path("read/<int:pk>/", views.reader, name="reader"),
    path("favorites/", views.reader_only(views.home), {"favorites": True}, name="favorites"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.read_notices, name="read-notices"),
    path("api/resources/<int:pk>/availability/", views.api_availability, name="availability"),
    path("api/seats/<int:pk>/", views.validate_seat, name="validate-seat"),
    path("manage/", staff.manage, name="manage"),
    path("manage/new/", staff.edit, name="create"),
    path("manage/<int:pk>/edit/", staff.edit, name="edit"),
    path("manage/<int:pk>/pause/", staff.pause, name="pause"),
    path("manage/readers/", staff.readers, name="readers"),
    path("manage/readers/new/", staff.add_reader, name="new-reader"),
    path("manage/readers/<int:pk>/toggle/", staff.toggle_reader, name="toggle-reader"),
    path("manage/reports/", staff.reports, name="reports"),
    path("manage/reports/export/", staff.export, name="export"),
]

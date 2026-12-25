from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class Kind(models.TextChoices):
    BOOK = "book", "电子图书"
    JOURNAL = "journal", "学术期刊"
    DATABASE = "database", "数据库"
    COURSE = "course", "在线课程"


class Cover(models.TextChoices):
    WAVE = "wave", "蓝色波谱"
    SUN = "sun", "山川日照"
    ORBIT = "orbit", "行星轨道"
    ARCH = "arch", "建筑拱廊"
    PLANT = "plant", "植物图谱"
    GRAPH = "graph", "数据网络"
    FORM = "form", "现代几何"
    SKY = "sky", "夜空星图"
    FLOW = "flow", "流体力学"
    COLUMN = "column", "古典石柱"
    RINGS = "rings", "同心圆环"
    FIELD = "field", "等高曲线"


class Resource(models.Model):
    title = models.CharField("资源名称", max_length=72)
    publisher = models.CharField("提供方", max_length=60)
    kind = models.CharField("资源类型", max_length=16, choices=Kind.choices)
    subject = models.CharField("学科", max_length=28)
    summary = models.CharField("简介", max_length=340)
    body = models.TextField("授权内容", max_length=40000)
    cover = models.CharField("封面", max_length=20, choices=Cover.choices, default=Cover.WAVE)
    capacity = models.PositiveSmallIntegerField(
        "并发席位", validators=[MinValueValidator(1), MaxValueValidator(999)]
    )
    duration = models.PositiveSmallIntegerField(
        "单次时长（分钟）", validators=[MinValueValidator(1), MaxValueValidator(1440)]
    )
    valid_from = models.DateTimeField("授权开始")
    valid_until = models.DateTimeField("授权结束")
    paused = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(capacity__range=(1, 999)), name="seat_limit"),
            models.CheckConstraint(condition=Q(duration__range=(1, 1440)), name="duration_range"),
            models.CheckConstraint(
                condition=Q(valid_from__lt=F("valid_until")), name="date_order"
            ),
            models.UniqueConstraint(fields=["title", "publisher"], name="resource_edition"),
        ]
        ordering = ["id"]

    def __str__(self):
        return self.title


class Seat(models.Model):
    class End(models.TextChoices):
        RETURN = "released", "已释放"
        EXPIRE = "expired", "已到期"
        REVOKE = "revoked", "已收回"

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="seats")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="seats")
    started_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=16, choices=End.choices, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "resource"], condition=Q(ended_at=None), name="one_live_seat"
            ),
            models.CheckConstraint(
                condition=Q(started_at__lt=F("expires_at")), name="seat_timeline"
            ),
            models.CheckConstraint(
                condition=Q(ended_at=None, reason="")
                | (Q(ended_at__isnull=False) & ~Q(reason="")),
                name="seat_end_reason",
            ),
        ]
        indexes = [models.Index(fields=["resource", "ended_at"])]


class Wait(models.Model):
    class End(models.TextChoices):
        CLAIM = "claimed", "已领取"
        CANCEL = "cancelled", "已取消"
        LAPSE = "lapsed", "已失效"
        REVOKE = "revoked", "已关闭"

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="waits")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="waits")
    joined_at = models.DateTimeField()
    hold_until = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=16, choices=End.choices, blank=True)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "resource"], condition=Q(ended_at=None), name="one_open_wait"
            ),
            models.CheckConstraint(
                condition=Q(hold_until=None) | Q(hold_until__gt=F("joined_at")),
                name="wait_timeline",
            ),
        ]
        indexes = [models.Index(fields=["resource", "ended_at", "hold_until"])]


class Notice(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notices")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="notices")
    event = models.CharField(max_length=16)
    message = models.CharField(max_length=180)
    created_at = models.DateTimeField()
    read_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["user", "read_at"])]


class Bookmark(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookmarks")
    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="bookmarks")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "resource"], name="one_bookmark")]


class DemoAccount(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="demo_account")
    code = models.CharField(max_length=16, unique=True)


class ReaderRevision(models.Model):
    """One row per changed reader. Accounts without a row start at revision zero."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="reader_revision")
    version = models.PositiveIntegerField(default=0)

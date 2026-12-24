"""Deterministic licensing rules. All validity intervals are half-open [start, end)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class Status(StrEnum):
    OPEN = "open"
    PENDING = "pending"
    EXPIRED = "expired"
    PAUSED = "paused"


class Refusal(Exception):
    def __init__(self, message: str, code: str, status: int = 409):
        self.code = code
        self.status = status
        self.message = message
        super().__init__(message)


REASONS = {
    Status.PAUSED: "授权已暂停，暂时无法申请。",
    Status.PENDING: "授权尚未生效，请在开始时间后申请。",
    Status.EXPIRED: "许可证已过期，无法申请席位。",
}


@dataclass(frozen=True, slots=True)
class LicensePolicy:
    valid_from: datetime
    valid_until: datetime
    capacity: int
    minutes: int
    paused: bool = False

    @classmethod
    def for_resource(cls, resource):
        return cls(
            resource.valid_from,
            resource.valid_until,
            resource.capacity,
            resource.duration,
            resource.paused,
        )

    def status(self, now: datetime) -> Status:
        if self.paused:
            return Status.PAUSED
        if now < self.valid_from:
            return Status.PENDING
        if now >= self.valid_until:
            return Status.EXPIRED
        return Status.OPEN

    def require_open(self, now: datetime):
        status = self.status(now)
        if status != Status.OPEN:
            raise Refusal(REASONS[status], status.value)

    def grant_until(self, now: datetime, used: int, reserved: int, owns_hold: bool) -> datetime:
        self.require_open(now)
        if used >= self.capacity or (not owns_hold and used + reserved >= self.capacity):
            raise Refusal("席位已满，可加入候补。有空位时会收到站内通知。", "full")
        return min(self.valid_until, now + timedelta(minutes=self.minutes))

    def availability(self, now: datetime, used: int, reserved: int) -> int:
        if self.status(now) != Status.OPEN:
            return 0
        return max(0, self.capacity - used - reserved)

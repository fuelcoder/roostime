"""Pure-Python clock, alarm, and countdown state machine logic."""

from __future__ import annotations

import calendar
import math
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Callable, Optional

WEEKDAYS_ZH = (
    "星期一",
    "星期二",
    "星期三",
    "星期四",
    "星期五",
    "星期六",
    "星期日",
)


def format_clock_time(dt: datetime) -> str:
    """Format time as HH:MM:SS."""
    return f"{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"


def format_clock_date(dt: datetime) -> str:
    """Format date as 'YYYY年M月D日 星期X' matching reference UI."""
    weekday = WEEKDAYS_ZH[dt.weekday()]
    return f"{dt.year}年{dt.month}月{dt.day}日 {weekday}"


def clamp_int(value: Optional[int], low: int, high: int, default: int) -> int:
    if value is None:
        return default
    return max(low, min(high, value))


@dataclass(frozen=True)
class AlarmTarget:
    """Concrete date-time target for the clock alarm."""

    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int

    def to_datetime(self) -> datetime:
        return datetime(
            self.year,
            self.month,
            self.day,
            self.hour,
            self.minute,
            self.second,
        )

    def format_badge(self) -> str:
        return (
            f"⏰ {self.year}/{self.month:02d}/{self.day:02d} "
            f"{self.hour:02d}:{self.minute:02d}:{self.second:02d}"
        )

    def should_trigger(self, now: datetime) -> bool:
        """Return True once wall-clock time reaches or passes the target."""
        return now >= self.to_datetime()


@dataclass(frozen=True)
class AlarmValidationResult:
    ok: bool
    alarm: Optional[AlarmTarget]
    message: str
    auto_adjusted: bool = False


def validate_and_create_alarm(
    year: Optional[int],
    month: Optional[int],
    day: Optional[int],
    hour: Optional[int],
    minute: Optional[int],
    second: Optional[int],
    now: Optional[datetime] = None,
) -> AlarmValidationResult:
    """Validate and clamp alarm fields, applying the smart +1 min rule for today."""
    current = now or datetime.now()
    y = clamp_int(year, 2020, 2099, current.year)
    mo = clamp_int(month, 1, 12, 1)
    max_day = calendar.monthrange(y, mo)[1]
    d = clamp_int(day, 1, max_day, 1)
    h = clamp_int(hour, 0, 23, 0)
    m = clamp_int(minute, 0, 59, 0)
    s = clamp_int(second, 0, 59, 0)

    target_dt = datetime(y, mo, d, h, m, s)
    if target_dt <= current:
        if (y, mo, d) == (current.year, current.month, current.day):
            future = current + timedelta(minutes=1)
            adjusted = AlarmTarget(
                year=future.year,
                month=future.month,
                day=future.day,
                hour=future.hour,
                minute=future.minute,
                second=0,
            )
            return AlarmValidationResult(
                ok=True,
                alarm=adjusted,
                message=f"已自动调整为 {adjusted.hour:02d}:{adjusted.minute:02d}",
                auto_adjusted=True,
            )
        return AlarmValidationResult(
            ok=False,
            alarm=None,
            message="闹钟时间必须晚于现在",
            auto_adjusted=False,
        )

    return AlarmValidationResult(
        ok=True,
        alarm=AlarmTarget(y, mo, d, h, m, s),
        message="闹钟已设定",
        auto_adjusted=False,
    )


def update_recent_times(
    recents: list[str],
    minutes: int,
    seconds: int,
    max_items: int = 5,
) -> list[str]:
    """Insert a countdown preset at the front, deduplicated and capped."""
    entry = f"{minutes:02d}:{seconds:02d}"
    updated = [item for item in recents if item != entry]
    updated.insert(0, entry)
    return updated[:max_items]


class CountdownStatus(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    ALERTING = "alerting"


class CountdownController:
    """Drift-free countdown state machine using wall-clock timestamps."""

    def __init__(
        self,
        initial_minutes: int = 25,
        initial_seconds: int = 0,
        now_ms_fn: Optional[Callable[[], float]] = None,
    ) -> None:
        self._now_ms = now_ms_fn or (lambda: time.time() * 1000.0)
        self.status: CountdownStatus = CountdownStatus.IDLE
        self.last_set_minutes: int = initial_minutes
        self.last_set_seconds: int = initial_seconds
        self._end_time_ms: Optional[float] = None
        self._remaining_at_pause_ms: Optional[float] = None

    def set_preset(self, minutes: int, seconds: int) -> None:
        self.last_set_minutes = max(0, min(999, minutes))
        self.last_set_seconds = max(0, min(59, seconds))

    def start(self, minutes: int, seconds: int) -> tuple[bool, bool]:
        """Start or resume the countdown.

        Returns:
            (started, should_save_recent)
        """
        m = max(0, min(999, minutes))
        s = max(0, min(59, seconds))
        if self.status == CountdownStatus.PAUSED and self._remaining_at_pause_ms is not None:
            self._end_time_ms = self._now_ms() + self._remaining_at_pause_ms
            self._remaining_at_pause_ms = None
            self.status = CountdownStatus.RUNNING
            return True, False

        if m == 0 and s == 0:
            return False, False

        self.last_set_minutes = m
        self.last_set_seconds = s
        duration_ms = (m * 60 + s) * 1000.0
        self._end_time_ms = self._now_ms() + duration_ms
        self._remaining_at_pause_ms = None
        self.status = CountdownStatus.RUNNING
        return True, True

    def tick(self) -> tuple[int, int, bool]:
        """Advance countdown check and return (minutes, seconds, just_finished)."""
        if self.status != CountdownStatus.RUNNING or self._end_time_ms is None:
            return self.last_set_minutes, self.last_set_seconds, False

        diff_ms = self._end_time_ms - self._now_ms()
        if diff_ms <= 0:
            self.status = CountdownStatus.ALERTING
            self._end_time_ms = None
            self._remaining_at_pause_ms = None
            return 0, 0, True

        total_seconds = math.ceil(diff_ms / 1000.0)
        return total_seconds // 60, total_seconds % 60, False

    def pause(self) -> bool:
        """Pause a running countdown. Returns True if state changed to PAUSED."""
        if self.status != CountdownStatus.RUNNING or self._end_time_ms is None:
            return False
        self._remaining_at_pause_ms = max(0.0, self._end_time_ms - self._now_ms())
        self._end_time_ms = None
        self.status = CountdownStatus.PAUSED
        return True

    def reset(self) -> tuple[int, int]:
        """Reset countdown to IDLE and return last set (minutes, seconds)."""
        self.status = CountdownStatus.IDLE
        self._end_time_ms = None
        self._remaining_at_pause_ms = None
        return self.last_set_minutes, self.last_set_seconds

    def stop_alarm(self) -> tuple[int, int]:
        """Stop alerting state and restore last set (minutes, seconds)."""
        return self.reset()

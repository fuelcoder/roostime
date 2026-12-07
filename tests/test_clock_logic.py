"""Unit tests for pure-Python clock, alarm, and countdown logic."""

from datetime import datetime

from roostime.core.clock_logic import (
    AlarmTarget,
    CountdownController,
    CountdownStatus,
    format_clock_date,
    format_clock_time,
    update_recent_times,
    validate_and_create_alarm,
)


def test_format_clock_time_and_date() -> None:
    dt = datetime(2026, 12, 7, 9, 5, 3)  # Monday
    assert format_clock_time(dt) == "09:05:03"
    assert format_clock_date(dt) == "2026年12月7日 星期一"

    sunday = datetime(2026, 12, 6, 23, 59, 59)
    assert format_clock_date(sunday) == "2026年12月6日 星期日"


def test_validate_alarm_future_ok() -> None:
    now = datetime(2026, 12, 7, 10, 0, 0)
    res = validate_and_create_alarm(2026, 12, 7, 10, 5, 30, now=now)
    assert res.ok is True
    assert res.auto_adjusted is False
    assert res.alarm == AlarmTarget(2026, 12, 7, 10, 5, 30)
    assert res.alarm.format_badge() == "⏰ 2026/12/07 10:05:30"


def test_validate_alarm_today_past_auto_adjusts_plus_one_minute() -> None:
    now = datetime(2026, 12, 7, 10, 30, 45)
    res = validate_and_create_alarm(2026, 12, 7, 10, 30, 0, now=now)
    assert res.ok is True
    assert res.auto_adjusted is True
    assert res.alarm == AlarmTarget(2026, 12, 7, 10, 31, 0)
    assert res.message == "已自动调整为 10:31"


def test_validate_alarm_today_midnight_rollover() -> None:
    now = datetime(2026, 12, 7, 23, 59, 30)
    res = validate_and_create_alarm(2026, 12, 7, 23, 59, 0, now=now)
    assert res.ok is True
    assert res.auto_adjusted is True
    assert res.alarm == AlarmTarget(2026, 12, 8, 0, 0, 0)


def test_validate_alarm_past_date_rejected() -> None:
    now = datetime(2026, 12, 7, 10, 0, 0)
    res = validate_and_create_alarm(2026, 12, 6, 23, 59, 0, now=now)
    assert res.ok is False
    assert res.alarm is None
    assert "必须晚于现在" in res.message


def test_validate_alarm_clamps_invalid_day_in_february() -> None:
    now = datetime(2026, 1, 1, 0, 0, 0)
    res = validate_and_create_alarm(2026, 2, 31, 8, 0, 0, now=now)
    assert res.ok is True
    assert res.alarm == AlarmTarget(2026, 2, 28, 8, 0, 0)


def test_alarm_should_trigger() -> None:
    alarm = AlarmTarget(2026, 12, 7, 10, 5, 10)
    assert alarm.should_trigger(datetime(2026, 12, 7, 10, 5, 9)) is False
    assert alarm.should_trigger(datetime(2026, 12, 7, 10, 5, 10)) is True
    assert alarm.should_trigger(datetime(2026, 12, 7, 10, 5, 12)) is True


def test_update_recent_times_dedup_and_cap() -> None:
    recents = ["25:00", "10:00", "05:00"]
    recents = update_recent_times(recents, 10, 0)
    assert recents == ["10:00", "25:00", "05:00"]
    for m in (15, 20, 30, 45):
        recents = update_recent_times(recents, m, 0)
    assert len(recents) == 5
    assert recents[0] == "45:00"


def test_countdown_lifecycle_and_sleep_recovery() -> None:
    fake_now = [10_000.0]
    ctrl = CountdownController(now_ms_fn=lambda: fake_now[0])

    # Zero duration refused
    assert ctrl.start(0, 0) == (False, False)

    # Start fresh 1:30
    started, save_recent = ctrl.start(1, 30)
    assert started is True
    assert save_recent is True
    assert ctrl.status == CountdownStatus.RUNNING

    # Advance 1.2s -> 88.8s remaining -> ceil -> 01:29
    fake_now[0] += 1200.0
    assert ctrl.tick() == (1, 29, False)

    # Pause & advance 50s while paused -> remaining should stay intact
    assert ctrl.pause() is True
    assert ctrl.status == CountdownStatus.PAUSED
    fake_now[0] += 50_000.0

    # Resume -> should NOT re-save recent
    started, save_recent = ctrl.start(1, 29)
    assert started is True
    assert save_recent is False

    # Simulate sleep past end_time
    fake_now[0] += 120_000.0
    assert ctrl.tick() == (0, 0, True)
    assert ctrl.status == CountdownStatus.ALERTING

    # Stop alarm restores last_set_time (01:30)
    assert ctrl.stop_alarm() == (1, 30)
    assert ctrl.status == CountdownStatus.IDLE

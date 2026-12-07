"""Headless Qt UI smoke tests for RoostimeWindow."""

from pathlib import Path

from roostime.core.audio import AudioEngine
from roostime.core.settings import SettingsStore
from roostime.ui.main_window import RoostimeWindow


def test_main_window_flows(qtbot, tmp_path: Path) -> None:
    store = SettingsStore(path=tmp_path / "settings.json")
    audio = AudioEngine(cache_dir=tmp_path / "audio")
    audio.is_muted = True  # avoid audio hardware dependency in headless CI

    win = RoostimeWindow(settings_store=store, audio_engine=audio)
    qtbot.addWidget(win)
    win.show()

    # Initial clock view active
    assert win.stack.currentWidget() is win.clock_view
    assert ":" in win.clock_view.clock_label.text()

    # Toggle theme persists
    initial_theme = win._current_theme
    win.toggle_theme()
    assert win._current_theme != initial_theme
    assert store.settings.theme == win._current_theme

    # Switch to timer mode, start, pause, reset
    win.switch_mode("timer")
    assert win.stack.currentWidget() is win.timer_view
    win.timer_view.set_time(0, 10)
    win.start_timer()
    assert win.timer_view.pause_btn.isVisible()
    assert not win.timer_view.min_input.isEnabled()

    win.pause_timer()
    assert win.timer_view.start_btn.isVisible()

    win.reset_timer()
    assert win.timer_view.min_input.text() == "00"
    assert win.timer_view.sec_input.text() == "10"
    assert win.timer_view.min_input.isEnabled()

    # Open & submit future alarm, then cancel
    win.switch_mode("clock")
    win.open_alarm_modal()
    assert win.alarm_overlay.isVisible()
    win._on_alarm_submitted(2099, 1, 1, 8, 30, 0)
    assert not win.alarm_overlay.isVisible()
    assert win.clock_view.alarm_badge.isVisible()
    assert "2099/01/01 08:30:00" in win.clock_view.alarm_badge.text()

    win.cancel_alarm()
    assert not win.clock_view.alarm_badge.isVisible()

    # Open ringtone modal and switch selection
    win.open_ringtone_modal()
    assert win.ringtone_overlay.isVisible()
    win._on_ringtone_selected("chime")
    assert store.settings.ringtone == "chime"
    assert win.top_nav.ringtone_btn.text() == "🎵"
    win.ringtone_overlay.hide()

    win.close()

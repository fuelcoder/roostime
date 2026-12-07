"""Main application window coordinating clock, countdown, alarms, themes, and fullscreen."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPropertyAnimation,
    Qt,
    QTimer,
)
from PySide6.QtGui import QGuiApplication, QKeyEvent, QMouseEvent, QResizeEvent
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from roostime import APP_NAME
from roostime.core.audio import RINGTONE_MAP, AudioEngine
from roostime.core.clock_logic import (
    AlarmTarget,
    CountdownController,
    CountdownStatus,
    format_clock_date,
    format_clock_time,
    update_recent_times,
    validate_and_create_alarm,
)
from roostime.core.settings import SettingsStore
from roostime.ui.theme import (
    build_stylesheet,
    compute_responsive_sizes,
    detect_system_theme,
    get_palette,
)
from roostime.ui.widgets.alarm_dialog import AlarmOverlay
from roostime.ui.widgets.clock_view import ClockView
from roostime.ui.widgets.ringtone_dialog import RingtoneOverlay
from roostime.ui.widgets.timer_view import TimerView
from roostime.ui.widgets.toast import ToastNotice
from roostime.ui.widgets.top_nav import TopNavBar


class RoostimeWindow(QMainWindow):
    """Primary desktop window for Roostime."""

    def __init__(
        self,
        settings_store: Optional[SettingsStore] = None,
        audio_engine: Optional[AudioEngine] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MainWindow")
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(760, 520)
        self.resize(1100, 720)

        self.store = settings_store or SettingsStore()
        self.audio = audio_engine or AudioEngine()
        self.countdown = CountdownController(initial_minutes=25, initial_seconds=0)

        self._mode: str = "clock"
        self._active_alarm: Optional[AlarmTarget] = None
        self._alarm_fired: bool = False
        self._is_alerting: bool = False
        self._current_theme: str = self.store.settings.theme or detect_system_theme()
        self._chrome_visible: bool = True

        # Central layout
        self.central_root = QWidget(self)
        self.central_root.setObjectName("CentralRoot")
        self.setCentralWidget(self.central_root)

        root_layout = QVBoxLayout(self.central_root)
        root_layout.setContentsMargins(0, 12, 0, 0)
        root_layout.setSpacing(0)

        self.top_nav = TopNavBar(self.central_root)
        self.stack = QStackedWidget(self.central_root)
        self.clock_view = ClockView(self.stack)
        self.timer_view = TimerView(self.stack)

        self.stack.addWidget(self.clock_view)
        self.stack.addWidget(self.timer_view)

        root_layout.addWidget(self.top_nav)
        root_layout.addWidget(self.stack, 1)

        # Opacity effects for fullscreen auto-hide chrome
        self._nav_opacity = QGraphicsOpacityEffect(self.top_nav)
        self._nav_opacity.setOpacity(1.0)
        self.top_nav.setGraphicsEffect(self._nav_opacity)

        self._controls_opacity = QGraphicsOpacityEffect(self.timer_view.controls_panel)
        self._controls_opacity.setOpacity(1.0)
        self.timer_view.controls_panel.setGraphicsEffect(self._controls_opacity)

        self._nav_anim: Optional[QPropertyAnimation] = None
        self._ctrl_anim: Optional[QPropertyAnimation] = None

        # Overlays (toast + modals)
        self.toast = ToastNotice(self)
        self.alarm_overlay = AlarmOverlay(self)
        self.ringtone_overlay = RingtoneOverlay(self)

        # Timers
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(250)
        self._clock_timer.timeout.connect(self._tick_clock)

        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(100)
        self._countdown_timer.timeout.connect(self._tick_countdown)

        self._beep_timer = QTimer(self)
        self._beep_timer.setInterval(1000)
        self._beep_timer.timeout.connect(self._play_active_ringtone)

        self._fullscreen_hide_timer = QTimer(self)
        self._fullscreen_hide_timer.setSingleShot(True)
        self._fullscreen_hide_timer.setInterval(2000)
        self._fullscreen_hide_timer.timeout.connect(self._hide_fullscreen_chrome)

        self._wire_signals()
        self._init_state()

        # Track mouse moves globally inside this window for fullscreen reveal & global click handling
        app = QGuiApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            try:
                app.styleHints().colorSchemeChanged.connect(self._on_system_color_scheme_changed)
            except Exception:
                pass

    def _wire_signals(self) -> None:
        self.top_nav.mode_changed.connect(self.switch_mode)
        self.top_nav.alarm_clicked.connect(self.open_alarm_modal)
        self.top_nav.ringtone_clicked.connect(self.open_ringtone_modal)
        self.top_nav.mute_clicked.connect(self.toggle_mute)
        self.top_nav.fullscreen_clicked.connect(self.toggle_fullscreen)
        self.top_nav.theme_clicked.connect(self.toggle_theme)

        self.timer_view.start_requested.connect(self.start_timer)
        self.timer_view.pause_requested.connect(self.pause_timer)
        self.timer_view.reset_requested.connect(self.reset_timer)
        self.timer_view.preset_selected.connect(self._on_preset_selected)

        self.alarm_overlay.alarm_submitted.connect(self._on_alarm_submitted)
        self.alarm_overlay.alarm_cancelled.connect(self.cancel_alarm)

        self.ringtone_overlay.ringtone_selected.connect(self._on_ringtone_selected)
        self.ringtone_overlay.ringtone_previewed.connect(self._on_ringtone_preview)

    def _init_state(self) -> None:
        ringtone_key = self.store.settings.ringtone
        meta = RINGTONE_MAP.get(ringtone_key, RINGTONE_MAP["classic"])
        self.top_nav.set_ringtone_icon(meta.icon)
        self.top_nav.set_alarm_active(False)
        self.top_nav.set_muted(self.audio.is_muted)

        self.timer_view.set_recent_times(self.store.settings.recent_times)
        self.apply_theme(self._current_theme)
        self._apply_responsive_metrics()

        self.switch_mode("clock")

    # ---------- Theme ----------

    def apply_theme(self, theme: str) -> None:
        self._current_theme = "dark" if theme == "dark" else "light"
        palette = get_palette(self._current_theme)
        self.setStyleSheet(build_stylesheet(palette))
        self.top_nav.set_theme(self._current_theme)

    def toggle_theme(self) -> None:
        next_theme = "light" if self._current_theme == "dark" else "dark"
        self.store.settings.theme = next_theme
        self.store.save()
        self.apply_theme(next_theme)

    def _on_system_color_scheme_changed(self, _scheme: object) -> None:
        if self.store.settings.theme is None:
            self.apply_theme(detect_system_theme())

    # ---------- Mode Switching ----------

    def switch_mode(self, mode: str) -> None:
        if mode not in ("clock", "timer"):
            return
        self._mode = mode
        self.top_nav.set_active_mode(mode)

        if mode == "timer":
            self.stack.setCurrentWidget(self.timer_view)
            self._clock_timer.stop()
        else:
            if self.countdown.status == CountdownStatus.RUNNING:
                self.pause_timer()
            elif self.countdown.status == CountdownStatus.ALERTING:
                self.stop_timer_alarm()
            self.stack.setCurrentWidget(self.clock_view)
            self._tick_clock()
            self._clock_timer.start()

    # ---------- Clock & Alarm ----------

    def _tick_clock(self) -> None:
        if self._alarm_fired:
            return
        now = datetime.now()
        self.clock_view.set_time_text(format_clock_time(now), format_clock_date(now))

        if self._active_alarm is not None and not self._is_alerting:
            if self._active_alarm.should_trigger(now):
                self._trigger_clock_alarm()

    def open_alarm_modal(self) -> None:
        self.ringtone_overlay.hide()
        self.alarm_overlay.open_with(self._active_alarm)

    def _on_alarm_submitted(
        self,
        year: int,
        month: int,
        day: int,
        hour: int,
        minute: int,
        second: int,
    ) -> None:
        result = validate_and_create_alarm(year, month, day, hour, minute, second)
        if not result.ok or result.alarm is None:
            self.toast.show_message(result.message)
            return

        self._active_alarm = result.alarm
        self._alarm_fired = False
        self.alarm_overlay.hide()
        self.top_nav.set_alarm_active(True)
        self.clock_view.set_alarm_badge(result.alarm.format_badge())
        self.toast.show_message(result.message)

    def cancel_alarm(self) -> None:
        self._active_alarm = None
        if self._alarm_fired:
            self._alarm_fired = False
            self._is_alerting = False
            self._beep_timer.stop()
            self.audio.stop_all()
        self.top_nav.set_alarm_active(False)
        self.clock_view.set_alarm_badge(None)
        self.clock_view.set_alerting(False)
        self.toast.show_message("闹钟已取消")

    def _trigger_clock_alarm(self) -> None:
        self._alarm_fired = True
        self._is_alerting = True
        self.clock_view.set_alerting(True)
        self._play_active_ringtone()
        self._beep_timer.start()

    def resume_clock_from_alarm(self) -> None:
        if not self._alarm_fired:
            return
        self._alarm_fired = False
        self._active_alarm = None
        self._is_alerting = False
        self._beep_timer.stop()
        self.audio.stop_all()
        self.clock_view.set_alerting(False)
        self.clock_view.set_alarm_badge(None)
        self.top_nav.set_alarm_active(False)
        self._tick_clock()

    # ---------- Countdown Timer ----------

    def _on_preset_selected(self, minutes: int, seconds: int) -> None:
        self.countdown.set_preset(minutes, seconds)

    def start_timer(self) -> None:
        if self._is_alerting and self.countdown.status == CountdownStatus.ALERTING:
            self.stop_timer_alarm()
            return

        m, s = self.timer_view.get_input_values()
        started, should_save_recent = self.countdown.start(m, s)
        if not started:
            return

        if should_save_recent:
            self.store.settings.recent_times = update_recent_times(
                self.store.settings.recent_times, m, s
            )
            self.store.save()
            self.timer_view.set_recent_times(self.store.settings.recent_times)

        self.timer_view.set_time(m, s) if should_save_recent else None
        self.timer_view.set_running_ui(running=True, inputs_locked=True)
        self._countdown_timer.start()

    def pause_timer(self) -> None:
        if self._is_alerting and self.countdown.status == CountdownStatus.ALERTING:
            self.stop_timer_alarm()
            return

        if self.countdown.pause():
            self._countdown_timer.stop()
            self.timer_view.set_running_ui(running=False, inputs_locked=True)

    def reset_timer(self) -> None:
        self._countdown_timer.stop()
        if self._is_alerting and self.countdown.status == CountdownStatus.ALERTING:
            self.stop_timer_alarm()
            return

        m, s = self.countdown.reset()
        self.timer_view.set_time(m, s)
        self.timer_view.set_running_ui(running=False, inputs_locked=False)

    def _tick_countdown(self) -> None:
        m, s, finished = self.countdown.tick()
        self.timer_view.set_time(m, s)
        if finished:
            self._trigger_timer_alarm()

    def _trigger_timer_alarm(self) -> None:
        self._countdown_timer.stop()
        self._is_alerting = True
        self.timer_view.set_alerting(True)
        self._play_active_ringtone()
        self._beep_timer.start()

    def stop_timer_alarm(self) -> None:
        if not self._is_alerting:
            return
        self._is_alerting = False
        self._beep_timer.stop()
        self.audio.stop_all()
        self.timer_view.set_alerting(False)
        m, s = self.countdown.stop_alarm()
        self.timer_view.set_time(m, s)
        self.timer_view.set_running_ui(running=False, inputs_locked=False)

    # ---------- Ringtone & Mute ----------

    def open_ringtone_modal(self) -> None:
        self.alarm_overlay.hide()
        self.ringtone_overlay.open_with(self.store.settings.ringtone)

    def _on_ringtone_selected(self, key: str) -> None:
        if key not in RINGTONE_MAP:
            return
        self.store.settings.ringtone = key
        self.store.save()
        self.top_nav.set_ringtone_icon(RINGTONE_MAP[key].icon)

    def _on_ringtone_preview(self, key: str) -> None:
        if self.audio.is_muted:
            self.toast.show_message("请先关闭静音模式")
            return
        self.audio.play(key)

    def _play_active_ringtone(self) -> None:
        self.audio.play(self.store.settings.ringtone)

    def toggle_mute(self) -> None:
        self.audio.is_muted = not self.audio.is_muted
        self.top_nav.set_muted(self.audio.is_muted)
        if self.audio.is_muted:
            self.audio.stop_all()
            self.toast.show_message("静音模式已开启")
        else:
            self.toast.show_message("响铃模式已开启")

    # ---------- Fullscreen & Chrome Auto-Hide ----------

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
            self._fullscreen_hide_timer.stop()
            self._set_chrome_visible(True)
        else:
            self.showFullScreen()
            self._fullscreen_hide_timer.start()

    def _hide_fullscreen_chrome(self) -> None:
        if self.isFullScreen() and not self._any_modal_open():
            self._set_chrome_visible(False)

    def _set_chrome_visible(self, visible: bool) -> None:
        if self._chrome_visible == visible:
            return
        self._chrome_visible = visible
        target = 1.0 if visible else 0.0

        self.top_nav.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not visible)
        self.timer_view.controls_panel.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, not visible
        )

        self._nav_anim = QPropertyAnimation(self._nav_opacity, b"opacity", self)
        self._nav_anim.setDuration(260)
        self._nav_anim.setStartValue(self._nav_opacity.opacity())
        self._nav_anim.setEndValue(target)
        self._nav_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._nav_anim.start()

        self._ctrl_anim = QPropertyAnimation(self._controls_opacity, b"opacity", self)
        self._ctrl_anim.setDuration(260)
        self._ctrl_anim.setStartValue(self._controls_opacity.opacity())
        self._ctrl_anim.setEndValue(target)
        self._ctrl_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._ctrl_anim.start()

    def _any_modal_open(self) -> bool:
        return self.alarm_overlay.isVisible() or self.ringtone_overlay.isVisible()

    # ---------- Events & Responsive Layout ----------

    def _apply_responsive_metrics(self) -> None:
        metrics = compute_responsive_sizes(self.width(), self.height())
        self.clock_view.apply_metrics(metrics)
        self.timer_view.apply_metrics(metrics)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_responsive_metrics()
        self.toast.reposition()
        if self.alarm_overlay.isVisible():
            self.alarm_overlay.setGeometry(self.rect())
        if self.ringtone_overlay.isVisible():
            self.ringtone_overlay.setGeometry(self.rect())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            if self.alarm_overlay.isVisible():
                self.alarm_overlay.hide()
                return
            if self.ringtone_overlay.isVisible():
                self.ringtone_overlay.hide()
                return
            if self.isFullScreen():
                self.toggle_fullscreen()
                return
        super().keyPressEvent(event)

    def _is_inside_protected_widget(self, widget: Optional[QWidget]) -> bool:
        cur = widget
        while cur is not None:
            if cur in (
                self.top_nav,
                self.timer_view.controls_panel,
                self.alarm_overlay,
                self.ringtone_overlay,
            ):
                return True
            if isinstance(cur, (QPushButton, QLineEdit)):
                return True
            cur = cur.parentWidget()
        return False

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if not isinstance(watched, QWidget) or watched.window() is not self:
            return super().eventFilter(watched, event)

        etype = event.type()
        if etype == QEvent.Type.MouseMove and self.isFullScreen():
            self._set_chrome_visible(True)
            self._fullscreen_hide_timer.start()
        elif etype == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton and not self._is_inside_protected_widget(
                watched
            ):
                if self._alarm_fired:
                    self.resume_clock_from_alarm()
                    return True
                if self._is_alerting and self.countdown.status == CountdownStatus.ALERTING:
                    self.stop_timer_alarm()
                    return True
        elif etype == QEvent.Type.MouseButtonDblClick and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton and not self._is_inside_protected_widget(
                watched
            ):
                self.toggle_fullscreen()
                return True

        return super().eventFilter(watched, event)

    def closeEvent(self, event: object) -> None:
        self._clock_timer.stop()
        self._countdown_timer.stop()
        self._beep_timer.stop()
        self._fullscreen_hide_timer.stop()
        self.audio.stop_all()
        app = QGuiApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().closeEvent(event)  # type: ignore[arg-type]

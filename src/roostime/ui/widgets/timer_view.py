"""Countdown timer mode view with editable MM:SS, action controls, and recent presets."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QFont, QIntValidator, QMouseEvent
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from roostime.ui.theme import ResponsiveMetrics, make_display_font


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class SelectAllLineEdit(QLineEdit):
    """Numeric line edit that selects all content on click, matching the HTML input."""

    def mousePressEvent(self, event: QMouseEvent) -> None:
        super().mousePressEvent(event)
        if self.isEnabled():
            QTimer.singleShot(0, self.selectAll)


class TimerView(QWidget):
    """Countdown view with MM:SS display, start/pause/reset buttons, and 5 recent cards."""

    start_requested = Signal()
    pause_requested = Signal()
    reset_requested = Signal()
    preset_selected = Signal(int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TimerView")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 0, 24, 48)
        root.setSpacing(0)

        # Center editable MM:SS area
        self.timer_display = QWidget(self)
        display_layout = QHBoxLayout(self.timer_display)
        display_layout.setContentsMargins(0, 0, 0, 0)
        display_layout.setSpacing(6)
        display_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.min_input = SelectAllLineEdit("25", self.timer_display)
        self.min_input.setObjectName("TimeInput")
        self.min_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.min_input.setValidator(QIntValidator(0, 999, self.min_input))
        self.min_input.setMaxLength(3)
        self.min_input.returnPressed.connect(self.start_requested.emit)

        self.colon_label = QLabel(":", self.timer_display)
        self.colon_label.setObjectName("TimeSeparator")
        self.colon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sec_input = SelectAllLineEdit("00", self.timer_display)
        self.sec_input.setObjectName("TimeInput")
        self.sec_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sec_input.setValidator(QIntValidator(0, 59, self.sec_input))
        self.sec_input.setMaxLength(2)
        self.sec_input.returnPressed.connect(self.start_requested.emit)

        display_layout.addWidget(self.min_input)
        display_layout.addWidget(self.colon_label)
        display_layout.addWidget(self.sec_input)

        # Bottom controls panel (buttons + recent cards)
        self.controls_panel = QWidget(self)
        self.controls_panel.setObjectName("ControlsPanel")
        controls_layout = QVBoxLayout(self.controls_panel)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(28)
        controls_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Action button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(30)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.start_btn = QPushButton("▶", self.controls_panel)
        self.start_btn.setObjectName("ActionBtn")
        self.start_btn.setProperty("variant", "start")
        self.start_btn.setFixedSize(72, 72)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.start_btn.setToolTip("开始")
        self.start_btn.clicked.connect(self.start_requested.emit)

        self.pause_btn = QPushButton("⏸", self.controls_panel)
        self.pause_btn.setObjectName("ActionBtn")
        self.pause_btn.setProperty("variant", "stop")
        self.pause_btn.setFixedSize(72, 72)
        self.pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pause_btn.setToolTip("暂停")
        self.pause_btn.hide()
        self.pause_btn.clicked.connect(self.pause_requested.emit)

        self.reset_btn = QPushButton("↺", self.controls_panel)
        self.reset_btn.setObjectName("ActionBtn")
        self.reset_btn.setFixedSize(72, 72)
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.reset_btn.setToolTip("重置")
        self.reset_btn.clicked.connect(self.reset_requested.emit)

        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.pause_btn)
        btn_row.addWidget(self.reset_btn)

        # Recent times row (placed visually below action buttons just like flex-direction: column-reverse)
        self.recent_container = QWidget(self.controls_panel)
        self.recent_container.setFixedHeight(84)
        self.recent_layout = QHBoxLayout(self.recent_container)
        self.recent_layout.setContentsMargins(0, 0, 0, 0)
        self.recent_layout.setSpacing(16)
        self.recent_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._recents_enabled = True

        controls_layout.addLayout(btn_row)
        controls_layout.addWidget(self.recent_container)

        root.addStretch(2)
        root.addWidget(self.timer_display, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addStretch(1)
        root.addWidget(self.controls_panel, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addSpacing(24)

        # Opacity breathing animation for alerting state
        self._display_opacity = QGraphicsOpacityEffect(self.timer_display)
        self._display_opacity.setOpacity(1.0)
        self.timer_display.setGraphicsEffect(self._display_opacity)

        self._breath_anim = QVariantAnimation(self)
        self._breath_anim.setDuration(1000)
        self._breath_anim.setStartValue(1.0)
        self._breath_anim.setKeyValueAt(0.5, 0.45)
        self._breath_anim.setEndValue(1.0)
        self._breath_anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._breath_anim.setLoopCount(-1)
        self._breath_anim.valueChanged.connect(self._on_breath_value)

    def _on_breath_value(self, value: object) -> None:
        if isinstance(value, (int, float)):
            self._display_opacity.setOpacity(float(value))

    def get_input_values(self) -> tuple[int, int]:
        try:
            m = int(self.min_input.text().strip() or "0")
        except ValueError:
            m = 0
        try:
            s = int(self.sec_input.text().strip() or "0")
        except ValueError:
            s = 0
        return max(0, min(999, m)), max(0, min(59, s))

    def set_time(self, minutes: int, seconds: int) -> None:
        self.min_input.setText(f"{minutes:02d}")
        self.sec_input.setText(f"{seconds:02d}")

    def set_running_ui(self, running: bool, inputs_locked: bool) -> None:
        self.min_input.setEnabled(not inputs_locked)
        self.sec_input.setEnabled(not inputs_locked)
        self.start_btn.setVisible(not running)
        self.pause_btn.setVisible(running)
        self.set_recents_enabled(not inputs_locked)

    def set_recents_enabled(self, enabled: bool) -> None:
        self._recents_enabled = enabled
        for idx in range(self.recent_layout.count()):
            item = self.recent_layout.itemAt(idx)
            widget = item.widget() if item else None
            if widget is not None:
                widget.setEnabled(enabled)

    def set_recent_times(self, recents: list[str]) -> None:
        while self.recent_layout.count():
            item = self.recent_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget is not None:
                widget.deleteLater()

        for time_str in recents:
            parts = time_str.split(":")
            if len(parts) != 2:
                continue
            m, s = int(parts[0]), int(parts[1])
            card = QPushButton(f"{m:02d}:{s:02d}", self.recent_container)
            card.setObjectName("RecentCard")
            card.setFixedSize(92, 80)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            card.setEnabled(self._recents_enabled)
            card.clicked.connect(lambda _checked=False, mm=m, ss=s: self._on_card_clicked(mm, ss))
            self.recent_layout.addWidget(card)

    def _on_card_clicked(self, minutes: int, seconds: int) -> None:
        if not self._recents_enabled:
            return
        self.set_time(minutes, seconds)
        self.preset_selected.emit(minutes, seconds)

    def set_alerting(self, alerting: bool) -> None:
        for widget in (self.min_input, self.colon_label, self.sec_input):
            widget.setProperty("alerting", alerting)
            _repolish(widget)
        if alerting:
            if self._breath_anim.state() != QVariantAnimation.State.Running:
                self._breath_anim.start()
        else:
            self._breath_anim.stop()
            self._display_opacity.setOpacity(1.0)

    def apply_metrics(self, metrics: ResponsiveMetrics) -> None:
        font = make_display_font(metrics.timer_px, QFont.Weight.Bold)
        self.min_input.setFont(font)
        self.colon_label.setFont(font)
        self.sec_input.setFont(font)
        self.min_input.setFixedWidth(metrics.input_width)
        self.sec_input.setFixedWidth(metrics.input_width)

"""Clock mode view with date, large HH:MM:SS display, alarm badge, and breathing alert."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

from roostime.ui.theme import ResponsiveMetrics, make_display_font


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class ClockView(QWidget):
    """Displays real-time date, large digital clock, optional alarm badge, and alert hint."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ClockView")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 80)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Group widget for breathing opacity animation when alarm fires
        self.content_group = QWidget(self)
        content_layout = QVBoxLayout(self.content_group)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(4)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.date_label = QLabel("", self.content_group)
        self.date_label.setObjectName("ClockDate")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.clock_label = QLabel("00:00:00", self.content_group)
        self.clock_label.setObjectName("ClockDisplay")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.alarm_badge = QLabel("", self.content_group)
        self.alarm_badge.setObjectName("AlarmBadge")
        self.alarm_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.alarm_badge.hide()

        content_layout.addWidget(self.date_label, 0, Qt.AlignmentFlag.AlignHCenter)
        content_layout.addWidget(self.clock_label, 0, Qt.AlignmentFlag.AlignHCenter)
        content_layout.addSpacing(12)
        content_layout.addWidget(self.alarm_badge, 0, Qt.AlignmentFlag.AlignHCenter)

        self.alarm_hint = QLabel("轻触任意位置关闭闹钟", self)
        self.alarm_hint.setObjectName("AlarmHint")
        self.alarm_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.alarm_hint.hide()

        layout.addStretch(2)
        layout.addWidget(self.content_group, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(18)
        layout.addWidget(self.alarm_hint, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(3)

        # Opacity breathing animation for alerting state
        self._opacity_effect = QGraphicsOpacityEffect(self.content_group)
        self._opacity_effect.setOpacity(1.0)
        self.content_group.setGraphicsEffect(self._opacity_effect)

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
            self._opacity_effect.setOpacity(float(value))

    def set_time_text(self, time_str: str, date_str: str) -> None:
        self.clock_label.setText(time_str)
        self.date_label.setText(date_str)

    def set_alarm_badge(self, text: str | None) -> None:
        if text:
            self.alarm_badge.setText(text)
            self.alarm_badge.show()
        else:
            self.alarm_badge.hide()

    def set_alerting(self, alerting: bool) -> None:
        for widget in (self.clock_label, self.date_label, self.alarm_badge):
            widget.setProperty("alerting", alerting)
            _repolish(widget)
        self.alarm_hint.setVisible(alerting)
        if alerting:
            if self._breath_anim.state() != QVariantAnimation.State.Running:
                self._breath_anim.start()
        else:
            self._breath_anim.stop()
            self._opacity_effect.setOpacity(1.0)

    def apply_metrics(self, metrics: ResponsiveMetrics) -> None:
        self.date_label.setFont(make_display_font(metrics.date_px, QFont.Weight.ExtraBold))
        self.clock_label.setFont(make_display_font(metrics.clock_px, QFont.Weight.Bold))

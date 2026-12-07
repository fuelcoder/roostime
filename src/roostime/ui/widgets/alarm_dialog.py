"""In-window modal overlay for setting or cancelling the clock alarm."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIntValidator, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from roostime.core.clock_logic import AlarmTarget


class _ChipInput(QLineEdit):
    def mousePressEvent(self, event: QMouseEvent) -> None:
        super().mousePressEvent(event)
        QTimer.singleShot(0, self.selectAll)


class AlarmOverlay(QFrame):
    """Dimmed modal overlay containing the Year/Month/Day + Hour/Min/Sec alarm form."""

    alarm_submitted = Signal(int, int, int, int, int, int)
    alarm_cancelled = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ModalOverlay")
        self.hide()

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame(self)
        self.card.setObjectName("ModalCard")
        self.card.setFixedWidth(390)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 18)
        shadow.setColor(QColor(0, 0, 0, 110))
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(28, 30, 28, 24)
        card_layout.setSpacing(18)

        title = QLabel("设定闹钟", self.card)
        title.setObjectName("ModalTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(title)

        # Row 1: Year - Month - Day
        date_row = QHBoxLayout()
        date_row.setSpacing(6)
        self.year_input = self._add_chip(date_row, "年", 2020, 2099, 4)
        date_row.addWidget(self._make_sep("-", "AlarmDash"))
        self.month_input = self._add_chip(date_row, "月", 1, 12, 2)
        date_row.addWidget(self._make_sep("-", "AlarmDash"))
        self.day_input = self._add_chip(date_row, "日", 1, 31, 2)
        card_layout.addLayout(date_row)

        # Row 2: Hour : Minute : Second
        time_row = QHBoxLayout()
        time_row.setSpacing(6)
        self.hour_input = self._add_chip(time_row, "时", 0, 23, 2)
        time_row.addWidget(self._make_sep(":", "AlarmColon"))
        self.min_input = self._add_chip(time_row, "分", 0, 59, 2)
        time_row.addWidget(self._make_sep(":", "AlarmColon"))
        self.sec_input = self._add_chip(time_row, "秒", 0, 59, 2)
        card_layout.addLayout(time_row)

        # Action buttons
        actions = QHBoxLayout()
        actions.setSpacing(10)

        self.cancel_btn = QPushButton("取消闹钟", self.card)
        self.cancel_btn.setObjectName("AlarmDangerBtn")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.hide()

        self.set_btn = QPushButton("设定闹钟", self.card)
        self.set_btn.setObjectName("AlarmPrimaryBtn")
        self.set_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.set_btn.clicked.connect(self._on_submit)

        actions.addWidget(self.cancel_btn, 1)
        actions.addWidget(self.set_btn, 1)
        card_layout.addLayout(actions)

        outer.addWidget(self.card)

    def _add_chip(
        self,
        parent_layout: QHBoxLayout,
        label_text: str,
        low: int,
        high: int,
        max_len: int,
    ) -> _ChipInput:
        col = QVBoxLayout()
        col.setSpacing(4)
        lbl = QLabel(label_text, self.card)
        lbl.setObjectName("AlarmChipLabel")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        edit = _ChipInput(self.card)
        edit.setObjectName("AlarmChipInput")
        edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        edit.setValidator(QIntValidator(low, high, edit))
        edit.setMaxLength(max_len)
        edit.returnPressed.connect(self._on_submit)

        col.addWidget(lbl)
        col.addWidget(edit)
        parent_layout.addLayout(col, 1)
        return edit

    def _make_sep(self, text: str, obj_name: str) -> QLabel:
        lbl = QLabel(text, self.card)
        lbl.setObjectName(obj_name)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setContentsMargins(0, 18, 0, 0)
        return lbl

    def open_with(self, active_alarm: Optional[AlarmTarget], now: Optional[datetime] = None) -> None:
        current = now or datetime.now()
        if active_alarm is not None:
            self.year_input.setText(str(active_alarm.year))
            self.month_input.setText(f"{active_alarm.month:02d}")
            self.day_input.setText(f"{active_alarm.day:02d}")
            self.hour_input.setText(f"{active_alarm.hour:02d}")
            self.min_input.setText(f"{active_alarm.minute:02d}")
            self.sec_input.setText(f"{active_alarm.second:02d}")
            self.cancel_btn.show()
        else:
            self.year_input.setText(str(current.year))
            self.month_input.setText(f"{current.month:02d}")
            self.day_input.setText(f"{current.day:02d}")
            self.hour_input.setText(f"{current.hour:02d}")
            self.min_input.setText(f"{current.minute:02d}")
            self.sec_input.setText("00")
            self.cancel_btn.hide()

        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def _parse(self, edit: QLineEdit, fallback: int) -> int:
        try:
            return int(edit.text().strip())
        except ValueError:
            return fallback

    def _on_submit(self) -> None:
        now = datetime.now()
        y = self._parse(self.year_input, now.year)
        mo = self._parse(self.month_input, now.month)
        d = self._parse(self.day_input, now.day)
        h = self._parse(self.hour_input, 0)
        m = self._parse(self.min_input, 0)
        s = self._parse(self.sec_input, 0)
        self.alarm_submitted.emit(y, mo, d, h, m, s)

    def _on_cancel(self) -> None:
        self.hide()
        self.alarm_cancelled.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self.card.geometry().contains(event.position().toPoint()):
            self.hide()
            event.accept()
            return
        super().mousePressEvent(event)

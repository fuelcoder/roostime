"""Floating top-center toast notification widget."""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
)
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget


class ToastNotice(QLabel):
    """Animated translucent blue pill toast matching the reference HTML."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ToastLabel")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

        self._anim_group: QParallelAnimationGroup | None = None

    def show_message(self, message: str, duration_ms: int = 1500) -> None:
        self._hide_timer.stop()
        if self._anim_group is not None:
            self._anim_group.stop()

        self.setText(message)
        self.adjustSize()
        self.resize(self.sizeHint().width() + 8, max(36, self.sizeHint().height()))

        parent = self.parentWidget()
        if parent is None:
            return

        x = (parent.width() - self.width()) // 2
        start_pos = QPoint(x, 84)
        end_pos = QPoint(x, 104)

        self.move(start_pos)
        self.show()
        self.raise_()

        pos_anim = QPropertyAnimation(self, b"pos", self)
        pos_anim.setDuration(240)
        pos_anim.setStartValue(start_pos)
        pos_anim.setEndValue(end_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        fade_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        fade_anim.setDuration(240)
        fade_anim.setStartValue(0.0)
        fade_anim.setEndValue(1.0)
        fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        group = QParallelAnimationGroup(self)
        group.addAnimation(pos_anim)
        group.addAnimation(fade_anim)
        self._anim_group = group
        group.start()

        self._hide_timer.start(duration_ms)

    def _fade_out(self) -> None:
        if self._anim_group is not None:
            self._anim_group.stop()

        start_pos = self.pos()
        end_pos = QPoint(start_pos.x(), max(64, start_pos.y() - 14))

        pos_anim = QPropertyAnimation(self, b"pos", self)
        pos_anim.setDuration(220)
        pos_anim.setStartValue(start_pos)
        pos_anim.setEndValue(end_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.InCubic)

        fade_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        fade_anim.setDuration(220)
        fade_anim.setStartValue(self._opacity.opacity())
        fade_anim.setEndValue(0.0)
        fade_anim.setEasingCurve(QEasingCurve.Type.InCubic)

        group = QParallelAnimationGroup(self)
        group.addAnimation(pos_anim)
        group.addAnimation(fade_anim)
        group.finished.connect(self.hide)
        self._anim_group = group
        group.start()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is not None and self.isVisible():
            x = (parent.width() - self.width()) // 2
            self.move(x, self.y())

"""In-window modal overlay for selecting and previewing synthesized ringtones."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from roostime.core.audio import RINGTONES, RingtoneMeta


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class _RingtoneRow(QFrame):
    clicked = Signal(str)
    preview_clicked = Signal(str)

    def __init__(self, meta: RingtoneMeta, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = meta.key
        self.setObjectName("RingtoneRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 12, 10)
        row.setSpacing(12)

        icon_lbl = QLabel(meta.icon, self)
        icon_lbl.setObjectName("RingtoneIcon")

        name_lbl = QLabel(meta.name, self)
        name_lbl.setObjectName("RingtoneName")

        self.preview_btn = QPushButton("▶", self)
        self.preview_btn.setObjectName("PreviewBtn")
        self.preview_btn.setFixedSize(36, 36)
        self.preview_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.preview_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.preview_btn.setToolTip("试听")
        self.preview_btn.clicked.connect(lambda: self.preview_clicked.emit(self.key))

        row.addWidget(icon_lbl)
        row.addWidget(name_lbl, 1)
        row.addWidget(self.preview_btn)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        _repolish(self)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self.preview_btn.geometry().contains(event.position().toPoint()):
            self.clicked.emit(self.key)
            event.accept()
            return
        super().mousePressEvent(event)


class RingtoneOverlay(QFrame):
    """Dimmed modal overlay listing all 4 synthesized ringtones with preview controls."""

    ringtone_selected = Signal(str)
    ringtone_previewed = Signal(str)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ModalOverlay")
        self.hide()

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame(self)
        self.card.setObjectName("ModalCard")
        self.card.setFixedWidth(368)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 18)
        shadow.setColor(QColor(0, 0, 0, 110))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 28, 24, 20)
        layout.setSpacing(10)

        title = QLabel("选择铃声", self.card)
        title.setObjectName("ModalTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(4)

        self._rows: dict[str, _RingtoneRow] = {}
        for meta in RINGTONES:
            row = _RingtoneRow(meta, self.card)
            row.clicked.connect(self._on_select)
            row.preview_clicked.connect(self.ringtone_previewed.emit)
            self._rows[meta.key] = row
            layout.addWidget(row)

        layout.addSpacing(6)

        close_btn = QPushButton("关闭", self.card)
        close_btn.setObjectName("ModalCloseBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_btn.clicked.connect(self.hide)
        layout.addWidget(close_btn)

        outer.addWidget(self.card)

    def open_with(self, current_key: str) -> None:
        self._highlight(current_key)
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def _highlight(self, selected_key: str) -> None:
        for key, row in self._rows.items():
            row.set_selected(key == selected_key)

    def _on_select(self, key: str) -> None:
        self._highlight(key)
        self.ringtone_selected.emit(key)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self.card.geometry().contains(event.position().toPoint()):
            self.hide()
            event.accept()
            return
        super().mousePressEvent(event)

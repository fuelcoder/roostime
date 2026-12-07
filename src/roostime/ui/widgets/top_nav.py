"""Top navigation bar with centered mode switcher and right-aligned utility tools."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QWidget


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class TopNavBar(QWidget):
    """Top navigation bar matching Solomon Clock v2.2 layout."""

    mode_changed = Signal(str)
    alarm_clicked = Signal()
    ringtone_clicked = Signal()
    mute_clicked = Signal()
    fullscreen_clicked = Signal()
    theme_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopNav")
        self.setFixedHeight(72)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(40, 16, 40, 8)
        outer.setSpacing(0)

        # Right toolbar container (5 buttons x 44px + 4 gaps x 12px = 268px)
        self.tools_widget = QWidget(self)
        tools_layout = QHBoxLayout(self.tools_widget)
        tools_layout.setContentsMargins(0, 0, 0, 0)
        tools_layout.setSpacing(12)

        self.alarm_btn = self._make_tool_btn("⏰", "设置闹钟")
        self.ringtone_btn = self._make_tool_btn("🔊", "选择铃声")
        self.mute_btn = self._make_tool_btn("🔔", "静音模式")
        self.fullscreen_btn = self._make_tool_btn("⛶", "全屏")
        self.theme_btn = self._make_tool_btn("🌙", "切换主题")

        self.alarm_btn.clicked.connect(self.alarm_clicked.emit)
        self.ringtone_btn.clicked.connect(self.ringtone_clicked.emit)
        self.mute_btn.clicked.connect(self.mute_clicked.emit)
        self.fullscreen_btn.clicked.connect(self.fullscreen_clicked.emit)
        self.theme_btn.clicked.connect(self.theme_clicked.emit)

        for btn in (
            self.alarm_btn,
            self.ringtone_btn,
            self.mute_btn,
            self.fullscreen_btn,
            self.theme_btn,
        ):
            tools_layout.addWidget(btn)

        # Mirror spacer on left so the mode switcher remains truly centered
        tools_width = 5 * 44 + 4 * 12
        self.tools_widget.setFixedWidth(tools_width)
        left_balance = QWidget(self)
        left_balance.setFixedWidth(tools_width)

        # Centered segmented mode switcher
        self.switcher = QFrame(self)
        self.switcher.setObjectName("ModeSwitcher")
        switcher_layout = QHBoxLayout(self.switcher)
        switcher_layout.setContentsMargins(4, 4, 4, 4)
        switcher_layout.setSpacing(2)

        self.tab_clock = QPushButton("时钟", self.switcher)
        self.tab_clock.setObjectName("ModeBtn")
        self.tab_clock.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tab_clock.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tab_clock.clicked.connect(lambda: self.mode_changed.emit("clock"))

        self.tab_timer = QPushButton("倒计时", self.switcher)
        self.tab_timer.setObjectName("ModeBtn")
        self.tab_timer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tab_timer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tab_timer.clicked.connect(lambda: self.mode_changed.emit("timer"))

        switcher_layout.addWidget(self.tab_clock)
        switcher_layout.addWidget(self.tab_timer)

        outer.addWidget(left_balance)
        outer.addStretch(1)
        outer.addWidget(self.switcher, 0, Qt.AlignmentFlag.AlignCenter)
        outer.addStretch(1)
        outer.addWidget(self.tools_widget)

        self.set_active_mode("clock")

    def _make_tool_btn(self, text: str, tooltip: str) -> QPushButton:
        btn = QPushButton(text, self.tools_widget)
        btn.setObjectName("ToolBtn")
        btn.setFixedSize(44, 44)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return btn

    def set_active_mode(self, mode: str) -> None:
        self.tab_clock.setProperty("active", mode == "clock")
        self.tab_timer.setProperty("active", mode == "timer")
        _repolish(self.tab_clock)
        _repolish(self.tab_timer)

    def set_alarm_active(self, active: bool) -> None:
        self.alarm_btn.setProperty("alarmActive", active)
        _repolish(self.alarm_btn)

    def set_ringtone_icon(self, icon: str) -> None:
        self.ringtone_btn.setText(icon)

    def set_muted(self, muted: bool) -> None:
        self.mute_btn.setText("🔕" if muted else "🔔")
        self.mute_btn.setProperty("muted", muted)
        _repolish(self.mute_btn)

    def set_theme(self, theme: str) -> None:
        self.theme_btn.setText("🌙" if theme == "dark" else "☀️")

"""Apple-inspired Light/Dark theme tokens, QSS generation, and responsive sizing."""

from __future__ import annotations

import sys
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str
    text_main: str
    text_sec: str
    btn_bg: str
    btn_hover: str
    tab_bg: str
    tab_active_bg: str
    apple_blue: str
    apple_blue_hover: str
    apple_blue_soft: str
    apple_red: str
    apple_red_soft: str
    apple_red_soft_hover: str
    card_border: str
    input_bg: str


LIGHT_PALETTE = ThemePalette(
    name="light",
    bg="#ffffff",
    text_main="#1d1d1f",
    text_sec="#86868b",
    btn_bg="#f5f5f7",
    btn_hover="#e8e8ed",
    tab_bg="#f5f5f7",
    tab_active_bg="#ffffff",
    apple_blue="#007AFF",
    apple_blue_hover="#0066D6",
    apple_blue_soft="rgba(0, 122, 255, 0.10)",
    apple_red="#FF3B30",
    apple_red_soft="rgba(255, 59, 48, 0.12)",
    apple_red_soft_hover="rgba(255, 59, 48, 0.22)",
    card_border="rgba(134, 134, 139, 0.16)",
    input_bg="#ffffff",
)

DARK_PALETTE = ThemePalette(
    name="dark",
    bg="#000000",
    text_main="#f5f5f7",
    text_sec="#86868b",
    btn_bg="#1c1c1e",
    btn_hover="#2c2c2e",
    tab_bg="#1c1c1e",
    tab_active_bg="#3a3a3c",
    apple_blue="#007AFF",
    apple_blue_hover="#1A88FF",
    apple_blue_soft="rgba(0, 122, 255, 0.18)",
    apple_red="#FF3B30",
    apple_red_soft="rgba(255, 59, 48, 0.18)",
    apple_red_soft_hover="rgba(255, 59, 48, 0.28)",
    card_border="rgba(134, 134, 139, 0.22)",
    input_bg="#000000",
)


def get_palette(theme: str) -> ThemePalette:
    return DARK_PALETTE if theme == "dark" else LIGHT_PALETTE


def detect_system_theme(app: QGuiApplication | None = None) -> str:
    """Detect current OS dark/light theme via Qt 6.5+ style hints."""
    instance = app or QGuiApplication.instance()
    if instance is None:
        return "light"
    try:
        scheme = instance.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
    except Exception:
        pass
    return "light"


def primary_font_family() -> str:
    if QGuiApplication.instance() is not None:
        family = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
        if family:
            return family
    if sys.platform == "darwin":
        return ".AppleSystemUIFont"
    if sys.platform == "win32":
        return "Segoe UI"
    return "Noto Sans"


def make_display_font(pixel_size: int, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
    font = QFont(primary_font_family())
    font.setPixelSize(max(12, pixel_size))
    font.setWeight(weight)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return font


@dataclass(frozen=True)
class ResponsiveMetrics:
    clock_px: int
    timer_px: int
    date_px: int
    input_width: int


def compute_responsive_sizes(width: int, height: int) -> ResponsiveMetrics:
    """Compute responsive pixel sizes mirroring the reference CSS clamp() rules."""
    clock_px = max(56, min(int(width * 0.155), int(height * 0.30)))
    timer_px = max(60, min(int(width * 0.20), int(height * 0.34)))
    date_px = max(18, min(int(width * 0.042), int(height * 0.068)))
    input_width = max(110, int(timer_px * 1.48))
    return ResponsiveMetrics(
        clock_px=clock_px,
        timer_px=timer_px,
        date_px=date_px,
        input_width=input_width,
    )


def build_stylesheet(p: ThemePalette) -> str:
    """Generate the complete QSS stylesheet for the active theme palette."""
    return f"""
    QMainWindow#MainWindow, QWidget#CentralRoot {{
        background-color: {p.bg};
        color: {p.text_main};
    }}

    QFrame#ModeSwitcher {{
        background-color: {p.tab_bg};
        border-radius: 14px;
    }}

    QPushButton#ModeBtn {{
        background-color: transparent;
        color: {p.text_sec};
        border: none;
        border-radius: 10px;
        padding: 8px 24px;
        font-size: 15px;
        font-weight: 600;
    }}
    QPushButton#ModeBtn:hover {{
        color: {p.text_main};
    }}
    QPushButton#ModeBtn[active="true"] {{
        background-color: {p.tab_active_bg};
        color: {p.text_main};
    }}

    QPushButton#ToolBtn {{
        background-color: {p.btn_bg};
        color: {p.text_main};
        border: 2px solid transparent;
        border-radius: 12px;
        font-size: 17px;
    }}
    QPushButton#ToolBtn:hover {{
        background-color: {p.btn_hover};
    }}
    QPushButton#ToolBtn[muted="true"] {{
        color: {p.apple_red};
    }}
    QPushButton#ToolBtn[alarmActive="true"] {{
        color: {p.apple_blue};
        border: 2px solid {p.apple_blue};
    }}

    QLabel#ClockDate {{
        color: {p.text_main};
        background: transparent;
    }}
    QLabel#ClockDate[alerting="true"] {{
        color: {p.apple_red};
    }}

    QLabel#ClockDisplay {{
        color: {p.text_main};
        background: transparent;
    }}
    QLabel#ClockDisplay[alerting="true"] {{
        color: {p.apple_red};
    }}

    QLabel#AlarmBadge {{
        color: {p.apple_blue};
        background-color: {p.apple_blue_soft};
        border-radius: 10px;
        padding: 6px 16px;
        font-size: 14px;
        font-weight: 600;
    }}
    QLabel#AlarmBadge[alerting="true"] {{
        color: {p.apple_red};
        background-color: {p.apple_red_soft};
    }}

    QLabel#AlarmHint {{
        color: {p.apple_red};
        background: transparent;
        font-size: 15px;
        font-weight: 500;
    }}

    QLineEdit#TimeInput {{
        background: transparent;
        border: none;
        color: {p.text_main};
        selection-background-color: {p.apple_blue};
        selection-color: #ffffff;
    }}
    QLineEdit#TimeInput[alerting="true"] {{
        color: {p.apple_red};
    }}

    QLabel#TimeSeparator {{
        background: transparent;
        color: {p.text_main};
    }}
    QLabel#TimeSeparator[alerting="true"] {{
        color: {p.apple_red};
    }}

    QPushButton#ActionBtn {{
        background-color: {p.btn_bg};
        color: {p.text_main};
        border: none;
        border-radius: 22px;
        font-size: 24px;
        font-weight: 600;
    }}
    QPushButton#ActionBtn:hover {{
        background-color: {p.btn_hover};
    }}
    QPushButton#ActionBtn[variant="start"] {{
        background-color: {p.apple_blue};
        color: #ffffff;
    }}
    QPushButton#ActionBtn[variant="start"]:hover {{
        background-color: {p.apple_blue_hover};
    }}
    QPushButton#ActionBtn[variant="stop"] {{
        background-color: {p.apple_red};
        color: #ffffff;
    }}
    QPushButton#ActionBtn[variant="stop"]:hover {{
        background-color: #E0352B;
    }}

    QPushButton#RecentCard {{
        background-color: {p.btn_bg};
        color: {p.text_main};
        border: 1px solid {p.card_border};
        border-radius: 20px;
        font-size: 20px;
        font-weight: 700;
    }}
    QPushButton#RecentCard:hover {{
        background-color: {p.btn_hover};
        border: 1.5px solid {p.apple_blue};
    }}
    QPushButton#RecentCard:disabled {{
        background-color: transparent;
        color: rgba(134, 134, 139, 0.35);
        border: 1px solid rgba(134, 134, 139, 0.12);
    }}

    QLabel#ToastLabel {{
        background-color: rgba(0, 122, 255, 0.92);
        color: #ffffff;
        border-radius: 18px;
        padding: 9px 22px;
        font-size: 14px;
        font-weight: 600;
    }}

    QFrame#ModalOverlay {{
        background-color: rgba(0, 0, 0, 0.45);
    }}

    QFrame#ModalCard {{
        background-color: {p.btn_bg};
        border-radius: 24px;
        border: 1px solid {p.card_border};
    }}

    QLabel#ModalTitle {{
        color: {p.text_main};
        font-size: 18px;
        font-weight: 700;
        background: transparent;
    }}

    QFrame#RingtoneRow {{
        background-color: transparent;
        border-radius: 12px;
        border: 2px solid transparent;
    }}
    QFrame#RingtoneRow:hover {{
        background-color: {p.btn_hover};
    }}
    QFrame#RingtoneRow[selected="true"] {{
        background-color: {p.btn_hover};
        border: 2px solid {p.apple_blue};
    }}

    QLabel#RingtoneIcon {{
        font-size: 22px;
        background: transparent;
    }}

    QLabel#RingtoneName {{
        color: {p.text_main};
        font-size: 15px;
        font-weight: 500;
        background: transparent;
    }}

    QPushButton#PreviewBtn {{
        background-color: {p.bg};
        color: {p.text_main};
        border: none;
        border-radius: 18px;
        font-size: 13px;
    }}
    QPushButton#PreviewBtn:hover {{
        background-color: {p.apple_blue};
        color: #ffffff;
    }}

    QPushButton#ModalCloseBtn {{
        background-color: {p.tab_bg};
        color: {p.text_main};
        border: 1px solid {p.card_border};
        border-radius: 12px;
        padding: 10px 16px;
        font-size: 15px;
        font-weight: 600;
    }}
    QPushButton#ModalCloseBtn:hover {{
        background-color: {p.btn_hover};
    }}

    QLabel#AlarmChipLabel {{
        color: {p.text_sec};
        font-size: 12px;
        font-weight: 600;
        background: transparent;
    }}

    QLineEdit#AlarmChipInput {{
        background-color: {p.input_bg};
        color: {p.text_main};
        border: 2px solid transparent;
        border-radius: 14px;
        padding: 12px 4px;
        font-size: 20px;
        font-weight: 700;
    }}
    QLineEdit#AlarmChipInput:focus {{
        border: 2px solid {p.apple_blue};
    }}

    QLabel#AlarmDash {{
        color: {p.text_sec};
        font-size: 18px;
        font-weight: 700;
        background: transparent;
    }}
    QLabel#AlarmColon {{
        color: {p.text_sec};
        font-size: 24px;
        font-weight: 400;
        background: transparent;
    }}

    QPushButton#AlarmPrimaryBtn {{
        background-color: {p.apple_blue};
        color: #ffffff;
        border: none;
        border-radius: 12px;
        padding: 12px 16px;
        font-size: 15px;
        font-weight: 600;
    }}
    QPushButton#AlarmPrimaryBtn:hover {{
        background-color: {p.apple_blue_hover};
    }}

    QPushButton#AlarmDangerBtn {{
        background-color: {p.apple_red_soft};
        color: {p.apple_red};
        border: none;
        border-radius: 12px;
        padding: 12px 16px;
        font-size: 15px;
        font-weight: 600;
    }}
    QPushButton#AlarmDangerBtn:hover {{
        background-color: {p.apple_red_soft_hover};
    }}
    """

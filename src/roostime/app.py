"""Application bootstrap for Roostime."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from roostime import APP_NAME, __version__
from roostime.ui.main_window import RoostimeWindow
from roostime.ui.theme import primary_font_family


def get_resource_path(relative_path: str) -> Path:
    """Resolve asset paths both in source checkout and PyInstaller bundles."""
    base = getattr(sys, "_MEIPASS", None)
    if base is not None:
        candidate = Path(base) / "roostime" / relative_path
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / relative_path


def create_application(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance()
    if isinstance(app, QApplication):
        return app

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_NAME)

    base_font = QFont(primary_font_family())
    base_font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(base_font)

    for candidate in ("assets/icon.png", "assets/icon.svg"):
        icon_path = get_resource_path(candidate)
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
            break

    return app


def main(argv: list[str] | None = None) -> int:
    app = create_application(argv)
    window = RoostimeWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

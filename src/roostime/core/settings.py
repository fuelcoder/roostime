"""Persistent application settings for Roostime."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from roostime import APP_NAME

DEFAULT_RECENT_TIMES = ["25:00", "10:00", "05:00"]
VALID_THEMES = {"light", "dark"}
VALID_RINGTONES = {"classic", "digital", "chime", "urgent"}
MAX_RECENT_TIMES = 5


def get_default_config_dir() -> Path:
    """Return the standard per-user configuration directory for the current OS."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / APP_NAME
        return Path.home() / "AppData" / "Roaming" / APP_NAME
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_NAME
    return Path.home() / ".config" / APP_NAME


def _is_valid_time_str(value: object) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    parts = value.split(":")
    if len(parts) != 2:
        return False
    try:
        m = int(parts[0])
        s = int(parts[1])
    except ValueError:
        return False
    return 0 <= m <= 999 and 0 <= s <= 59


@dataclass
class AppSettings:
    """User preferences persisted locally as JSON."""

    theme: Optional[str] = None  # None = follow system, "light", or "dark"
    ringtone: str = "classic"
    recent_times: list[str] = field(default_factory=lambda: list(DEFAULT_RECENT_TIMES))

    def normalize(self) -> None:
        if self.theme not in VALID_THEMES:
            self.theme = None
        if self.ringtone not in VALID_RINGTONES:
            self.ringtone = "classic"
        cleaned: list[str] = []
        for item in self.recent_times:
            if _is_valid_time_str(item):
                m_str, s_str = item.split(":")
                formatted = f"{int(m_str):02d}:{int(s_str):02d}"
                if formatted not in cleaned:
                    cleaned.append(formatted)
            if len(cleaned) >= MAX_RECENT_TIMES:
                break
        self.recent_times = cleaned if cleaned else list(DEFAULT_RECENT_TIMES)


class SettingsStore:
    """Loads and saves AppSettings to a JSON file."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = path or (get_default_config_dir() / "settings.json")
        self.settings = self.load()

    def load(self) -> AppSettings:
        if not self.path.exists():
            settings = AppSettings()
            settings.normalize()
            return settings
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Settings root must be an object")
            settings = AppSettings(
                theme=raw.get("theme"),
                ringtone=raw.get("ringtone", "classic"),
                recent_times=raw.get("recent_times", list(DEFAULT_RECENT_TIMES)),
            )
            settings.normalize()
            return settings
        except (OSError, ValueError, TypeError):
            settings = AppSettings()
            settings.normalize()
            return settings

    def save(self) -> None:
        self.settings.normalize()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "theme": self.settings.theme,
            "ringtone": self.settings.ringtone,
            "recent_times": self.settings.recent_times,
        }
        tmp_path = self.path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.path)

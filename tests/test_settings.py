"""Unit tests for JSON SettingsStore persistence and fallback behavior."""

from pathlib import Path

from roostime.core.settings import DEFAULT_RECENT_TIMES, SettingsStore


def test_settings_defaults_when_missing(tmp_path: Path) -> None:
    store = SettingsStore(path=tmp_path / "settings.json")
    assert store.settings.theme is None
    assert store.settings.ringtone == "classic"
    assert store.settings.recent_times == DEFAULT_RECENT_TIMES


def test_settings_save_and_reload(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path=path)
    store.settings.theme = "dark"
    store.settings.ringtone = "chime"
    store.settings.recent_times = ["15:00", "05:30"]
    store.save()

    reloaded = SettingsStore(path=path)
    assert reloaded.settings.theme == "dark"
    assert reloaded.settings.ringtone == "chime"
    assert reloaded.settings.recent_times == ["15:00", "05:30"]


def test_settings_corrupted_file_falls_back(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not valid json", encoding="utf-8")

    store = SettingsStore(path=path)
    assert store.settings.theme is None
    assert store.settings.ringtone == "classic"
    assert store.settings.recent_times == DEFAULT_RECENT_TIMES


def test_settings_normalizes_invalid_values(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        '{"theme": "neon", "ringtone": "bad", "recent_times": ["bad", "1:5", "1:5", "20:00", "10:00", "05:00", "03:00", "01:00"]}',
        encoding="utf-8",
    )
    store = SettingsStore(path=path)
    assert store.settings.theme is None
    assert store.settings.ringtone == "classic"
    assert store.settings.recent_times == ["01:05", "20:00", "10:00", "05:00", "03:00"]

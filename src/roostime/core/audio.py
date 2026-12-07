"""Pure-Python ringtone PCM WAV synthesizer and QtMultimedia playback engine."""

from __future__ import annotations

import io
import math
import struct
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class RingtoneMeta:
    key: str
    name: str
    icon: str


RINGTONES: tuple[RingtoneMeta, ...] = (
    RingtoneMeta(key="classic", name="经典蜂鸣", icon="🔊"),
    RingtoneMeta(key="digital", name="数字闹钟", icon="📟"),
    RingtoneMeta(key="chime", name="柔和风铃", icon="🎵"),
    RingtoneMeta(key="urgent", name="急促警报", icon="🚨"),
)

RINGTONE_MAP: dict[str, RingtoneMeta] = {r.key: r for r in RINGTONES}

SAMPLE_RATE = 44100


def _oscillator(wave_type: str, phase: float) -> float:
    frac = phase - math.floor(phase)
    if wave_type == "sine":
        return math.sin(2.0 * math.pi * frac)
    if wave_type == "square":
        return 1.0 if frac < 0.5 else -1.0
    if wave_type == "sawtooth":
        return 2.0 * frac - 1.0
    if wave_type == "triangle":
        return 4.0 * abs(frac - 0.5) - 1.0
    raise ValueError(f"Unsupported wave type: {wave_type}")


def _add_voice(
    buffer: list[float],
    sample_rate: int,
    wave_type: str,
    freq: float,
    start_s: float,
    duration_s: float,
    attack_s: float,
    peak_gain: float,
    freq_start_s: Optional[float] = None,
) -> None:
    """Synthesize a single oscillator voice with linear attack & exponential decay."""
    start_idx = max(0, int(start_s * sample_rate))
    end_idx = min(len(buffer), int((start_s + duration_s) * sample_rate))
    actual_freq_start = start_s if freq_start_s is None else freq_start_s
    decay_duration = max(1e-4, duration_s - attack_s)
    end_gain = 0.001

    for i in range(start_idx, end_idx):
        t_abs = i / sample_rate
        t_rel = t_abs - start_s
        if t_rel < 0.0:
            continue

        if t_rel < attack_s and attack_s > 0.0:
            gain = peak_gain * (t_rel / attack_s)
        else:
            progress = min(1.0, (t_rel - attack_s) / decay_duration)
            gain = peak_gain * ((end_gain / peak_gain) ** progress)

        # Match Web Audio behavior where oscillator starts at start_s and switches freq at freq_start_s
        active_freq = freq if t_abs >= actual_freq_start else 440.0
        sample = _oscillator(wave_type, active_freq * t_rel) * gain
        buffer[i] += sample


def synthesize_ringtone_wav(key: str, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Generate 16-bit mono PCM WAV bytes for the specified ringtone key."""
    if key not in RINGTONE_MAP:
        raise KeyError(f"Unknown ringtone key: {key}")

    if key == "classic":
        total_duration = 0.85
        buf = [0.0] * int(total_duration * sample_rate)
        for idx, freq in enumerate((800.0, 1200.0)):
            _add_voice(
                buf,
                sample_rate,
                wave_type="square",
                freq=freq,
                start_s=0.0,
                duration_s=0.8,
                attack_s=0.05,
                peak_gain=0.22,
                freq_start_s=idx * 0.1,
            )
    elif key == "digital":
        total_duration = 0.55
        buf = [0.0] * int(total_duration * sample_rate)
        for idx, freq in enumerate((1000.0, 1400.0, 1800.0)):
            _add_voice(
                buf,
                sample_rate,
                wave_type="sawtooth",
                freq=freq,
                start_s=0.0,
                duration_s=0.5,
                attack_s=0.03,
                peak_gain=0.16,
                freq_start_s=idx * 0.08,
            )
    elif key == "chime":
        total_duration = 1.25
        buf = [0.0] * int(total_duration * sample_rate)
        for idx, freq in enumerate((523.0, 659.0, 784.0)):
            _add_voice(
                buf,
                sample_rate,
                wave_type="sine",
                freq=freq,
                start_s=idx * 0.18,
                duration_s=max(0.4, 1.2 - idx * 0.18),
                attack_s=0.05,
                peak_gain=0.30,
            )
    elif key == "urgent":
        total_duration = 0.85
        buf = [0.0] * int(total_duration * sample_rate)
        for idx in range(4):
            pulse_start = idx * 0.15
            _add_voice(
                buf,
                sample_rate,
                wave_type="triangle",
                freq=880.0,
                start_s=pulse_start,
                duration_s=0.3,
                attack_s=0.02,
                peak_gain=0.32,
            )
    else:
        raise KeyError(f"Unknown ringtone key: {key}")

    # Convert floating-point samples to 16-bit signed PCM with safe clipping
    pcm_frames = bytearray()
    for val in buf:
        clamped = max(-0.98, min(0.98, val))
        pcm_frames.extend(struct.pack("<h", int(clamped * 32767)))

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm_frames))
    return out.getvalue()


class AudioEngine:
    """Manages cached WAV ringtones and plays them via QtMultimedia."""

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self.is_muted: bool = False
        self._cache_dir = cache_dir or (Path(tempfile.gettempdir()) / "roostime_audio_v1")
        self._wav_paths: dict[str, Path] = {}
        self._effects: dict[str, object] = {}
        self._qt_ready: bool = False
        self._ensure_wav_files()

    def _ensure_wav_files(self) -> None:
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            for rt in RINGTONES:
                wav_path = self._cache_dir / f"{rt.key}.wav"
                if not wav_path.exists() or wav_path.stat().st_size == 0:
                    wav_path.write_bytes(synthesize_ringtone_wav(rt.key))
                self._wav_paths[rt.key] = wav_path
        except OSError:
            pass

    def _ensure_qt_effects(self) -> None:
        if self._qt_ready:
            return
        self._qt_ready = True
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect

            for key, path in self._wav_paths.items():
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setLoopCount(1)
                effect.setVolume(0.9)
                self._effects[key] = effect
        except Exception:
            self._effects.clear()

    def play(self, key: str) -> bool:
        """Play the given ringtone once if not muted. Returns True if triggered."""
        if self.is_muted:
            return False
        if key not in RINGTONE_MAP:
            key = "classic"
        self._ensure_qt_effects()
        effect = self._effects.get(key)
        if effect is None:
            return False
        try:
            effect.stop()  # type: ignore[attr-defined]
            effect.play()  # type: ignore[attr-defined]
            return True
        except Exception:
            return False

    def stop_all(self) -> None:
        for effect in self._effects.values():
            try:
                effect.stop()  # type: ignore[attr-defined]
            except Exception:
                pass

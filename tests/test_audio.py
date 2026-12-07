"""Unit tests for pure-Python ringtone WAV synthesis and AudioEngine."""

import io
import struct
import wave
from pathlib import Path

import pytest

from roostime.core.audio import RINGTONES, SAMPLE_RATE, AudioEngine, synthesize_ringtone_wav


@pytest.mark.parametrize("key", [r.key for r in RINGTONES])
def test_synthesize_ringtone_wav_valid_pcm(key: str) -> None:
    data = synthesize_ringtone_wav(key)
    assert data[:4] == b"RIFF"

    with wave.open(io.BytesIO(data), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == SAMPLE_RATE
        nframes = wf.getnframes()
        assert nframes > int(0.4 * SAMPLE_RATE)

        raw = wf.readframes(nframes)
        samples = struct.unpack(f"<{nframes}h", raw)
        peak = max(abs(s) for s in samples)
        assert peak > 1000  # non-silent waveform


def test_synthesize_unknown_ringtone_raises() -> None:
    with pytest.raises(KeyError):
        synthesize_ringtone_wav("nonexistent")


def test_audio_engine_caches_wavs_and_respects_mute(tmp_path: Path) -> None:
    engine = AudioEngine(cache_dir=tmp_path)
    for rt in RINGTONES:
        wav_file = tmp_path / f"{rt.key}.wav"
        assert wav_file.exists()
        assert wav_file.stat().st_size > 1000

    engine.is_muted = True
    assert engine.play("classic") is False

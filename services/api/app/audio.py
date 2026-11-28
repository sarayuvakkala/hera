"""Small WAV helpers shared by speaker verification and voice cloning (no model, no network)."""

from __future__ import annotations

import io

import numpy as np


class AudioError(ValueError):
    """The bytes are not audio we can read."""


def read_wav(wav: bytes, rate: int = 16000) -> np.ndarray:
    """Any WAV (or other soundfile-readable audio) to float32 mono at `rate` Hz."""
    import soundfile as sf  # imported here so the rest of the app never needs it

    try:
        data, source_rate = sf.read(io.BytesIO(wav), dtype="float32", always_2d=True)
    except Exception as exc:
        raise AudioError("the audio could not be read") from exc
    mono = data.mean(axis=1) if data.shape[1] > 1 else data[:, 0]
    if source_rate != rate and len(mono):
        target = max(1, int(round(len(mono) * rate / source_rate)))
        mono = np.interp(np.linspace(0, len(mono) - 1, target), np.arange(len(mono)), mono).astype("float32")
    return np.ascontiguousarray(mono, dtype="float32")


def write_wav(audio: np.ndarray, rate: int = 16000) -> bytes:
    """float32 mono to a 16-bit PCM WAV."""
    import soundfile as sf

    buffer = io.BytesIO()
    sf.write(buffer, np.clip(audio, -1.0, 1.0), rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()

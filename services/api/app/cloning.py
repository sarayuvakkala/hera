"""Reference clips for voice cloning (Sarvam Instant Voice Cloning, sent inline with every request).

Measured limits (Sarvam docs, 28 Nov): a reference may be up to 15 s and 10 MB; 10-15 s of one clean speaker
is recommended. We never save a voice at Sarvam: her sample stays on her device and comes back with each ride.
ONLY HER voice is ever cloned, with her consent. The driver's voice is never cloned (team decision, 28 Nov).
Nothing here touches the disk.
"""

from __future__ import annotations

import numpy as np

from . import config
from .audio import AudioError, read_wav, write_wav

RATE = 16000
_FRAME = 320  # 20 ms
_GAP = np.zeros(int(0.15 * RATE), dtype="float32")


def trim_silence(audio: np.ndarray, floor: float = 0.012) -> np.ndarray:
    """Cut quiet audio from both ends. A clip that is quiet everywhere comes back empty."""
    n = len(audio) // _FRAME
    if n == 0:
        return audio[:0]
    energy = np.sqrt((audio[: n * _FRAME].reshape(n, _FRAME) ** 2).mean(axis=1))
    loud = np.flatnonzero(energy > max(floor, 0.15 * float(energy.max())))
    if loud.size == 0:
        return audio[:0]
    return audio[max(0, loud[0] - 2) * _FRAME : min(n, loud[-1] + 3) * _FRAME]


def _fits(seconds: float) -> bool:
    return seconds >= config.CLONE_MIN_REFERENCE_SECONDS


def reference_from_clips(clips: list[bytes]) -> bytes | None:
    """Her setup clips joined into one reference of at most CLONE_MAX_REFERENCE_SECONDS, or None if unusable."""
    pieces: list[np.ndarray] = []
    for clip in clips:
        try:
            piece = trim_silence(read_wav(clip, RATE))
        except AudioError:
            continue
        if len(piece):
            pieces.append(piece)
    if not pieces:
        return None
    joined = pieces[0]
    for piece in pieces[1:]:
        joined = np.concatenate([joined, _GAP, piece])
    joined = joined[: int(config.CLONE_MAX_REFERENCE_SECONDS * RATE)]
    return write_wav(joined, RATE) if _fits(len(joined) / RATE) else None


def check_reference(wav: bytes) -> bytes | None:
    """A sample that came back from the browser: re-checked and re-capped. None if it is not usable."""
    return reference_from_clips([wav])

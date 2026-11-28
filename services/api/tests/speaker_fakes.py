"""A fake speaker model for tests. A 'voice' is a number: voice 0 is a low steady tone, voice 1 a higher
one, and so on, each with its own overtones plus a little noise. The fake model turns audio into a vector
that depends on those tones, so the SAME voice (different noise, different length) gives nearly the same
vector and DIFFERENT voices give clearly different ones. Real audio bytes go through the real decoding,
calibration, time limit and fallback code; only the neural network is replaced."""

import io
import time

import numpy as np
import soundfile as sf

from app import config
from app.speaker import SpeakerService, Voiceprint, unit

RATE = config.SPEAKER_SAMPLE_RATE
MODEL_NAME = config.SPEAKER_MODEL_ID


def make_audio(voice: int, seconds: float = 3.0, seed: int = 0, rate: int = RATE) -> np.ndarray:
    rng = np.random.default_rng(seed * 1000 + voice)
    t = np.arange(int(seconds * rate)) / rate
    f0 = 170 + 97 * voice
    tone = sum(np.sin(2 * np.pi * f0 * k * t + voice) / k for k in (1, 2, 3, 5))
    return (0.2 * tone + 0.01 * rng.standard_normal(len(t))).astype("float32")


def make_wav(voice: int, seconds: float = 3.0, seed: int = 0, rate: int = RATE, channels: int = 1) -> bytes:
    audio = make_audio(voice, seconds, seed, rate)
    if channels > 1:
        audio = np.stack([audio] * channels, axis=1)
    buffer = io.BytesIO()
    sf.write(buffer, audio, rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def features(audio: np.ndarray) -> np.ndarray:
    spectrum = np.abs(np.fft.rfft(audio[: RATE * 3] * np.hanning(min(len(audio), RATE * 3)), n=RATE * 3))
    bands = np.array([spectrum[i : i + 40].sum() for i in range(100, 3700, 40)])
    logged = np.log1p(100 * bands)
    return (logged - logged.mean()).astype("float32")


class FakeModel:
    name = MODEL_NAME

    def __init__(self, delay: float = 0.0, error: Exception | None = None, vector: np.ndarray | None = None):
        self.delay, self.error, self.vector, self.calls = delay, error, vector, 0

    def embed(self, audio: np.ndarray) -> np.ndarray:
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.error:
            raise self.error
        return self.vector if self.vector is not None else features(audio)


def reference_vectors(voices=(5, 6, 7, 8, 9)) -> list[np.ndarray]:
    return [features(make_audio(v, 3.0, seed=99)) for v in voices]


async def loaded_service(model: FakeModel | None = None, references="default", mode: str = "auto") -> SpeakerService:
    model = model or FakeModel()
    refs = reference_vectors() if references == "default" else references
    service = SpeakerService(loader=lambda: model, references=refs, mode=mode)
    await service.load()
    return service


def voiceprint_for(**kwargs) -> Voiceprint:
    base = {"model": MODEL_NAME, "embedding": unit(np.arange(1, 9)), "genuine": 0.8, "impostor": 0.1, "references": 5}
    base.update(kwargs)
    return Voiceprint(**base)


class StubService:
    """Stands in for SpeakerService when only the judge's decisions are being tested."""

    model_name = MODEL_NAME

    def __init__(self, score=0.9, loaded=True, error=None):
        self.value, self.is_loaded, self.error = score, loaded, error

    async def score(self, voiceprint, wav, timeout=None):
        if self.error:
            raise self.error
        return self.value

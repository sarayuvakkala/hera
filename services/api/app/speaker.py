"""Speaker verification: is this voice HERS?

How it works
  * A model (SpeechBrain ECAPA, on the CPU) turns a few seconds of speech into a vector, a "voice print".
  * At setup, her three reading clips give her voiceprint: the average of their vectors.
  * Later, a clip is compared with her voiceprint. The raw match (cosine) is hard to use: for ECAPA the same
    person scores around 0.3 to 0.8 and other people around 0 to 0.3. So the score is CALIBRATED to 0..1 using
    two numbers measured at setup: how well her own clips match each other ("genuine") and how well a set of
    other reference voices match her ("impostor"). 0 means "as unlike her as other people", 1 means "as like
    her as her own clips". Only then do the thresholds in the PRD (0.75 wake, 0.60 safe phrase, 0.80 cancel) mean
    anything.
  * The voiceprint is an opaque string the browser keeps on her device and sends back per request. The server
    stores nothing.

Safety of the design
  * The model downloads and loads in the BACKGROUND after the app starts. Until it is loaded, and whenever it
    fails, is too slow, is busy or the clip is too short, every call falls back to language routing (Hindi or
    English is her, Kannada is the driver). That is the old stand-in: weaker, but never blocking.
  * Every call has a time limit (SPEAKER_TIMEOUT_SECONDS).
  * The health check reports "loaded" only when the model is really loaded.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import io
import json
import logging
import math
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal, Protocol

import numpy as np

from . import config
from .audio import AudioError, read_wav
from .ride import LanguageRoutingJudge, VoiceJudge, VoiceResult
from .speech import Transcript

log = logging.getLogger("hera.speaker")
SR = config.SPEAKER_SAMPLE_RATE
MAX_VOICEPRINT_CHARS = 16_000
VOICEPRINT_VERSION = 1


# --- errors ---------------------------------------------------------------------------
class SpeakerUnavailable(Exception):
    """This one call cannot be judged (model not loaded, too slow, busy, clip too short). Use language routing."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class SpeakerAudioError(Exception):
    """The audio could not be read."""


class BadVoiceprint(Exception):
    """The voiceprint is malformed, or was made with a different model."""


class VoiceUnreliable(Exception):
    """Her three reading clips do not make a reliable voiceprint (too different, or too noisy)."""

    def __init__(self, message: str, *, genuine: float, impostor: float) -> None:
        super().__init__(message)
        self.genuine, self.impostor = genuine, impostor


class ClipTooShort(Exception):
    pass


# --- audio and vectors ---------------------------------------------------------------------
def decode_wav(wav: bytes) -> np.ndarray:
    """Any WAV (or other soundfile-readable audio) to float32 mono at 16 kHz."""
    try:
        return read_wav(wav, SR)
    except AudioError as exc:
        raise SpeakerAudioError("the audio could not be read") from exc


def unit(vector: np.ndarray) -> np.ndarray:
    v = np.asarray(vector, dtype="float64").ravel()
    return (v / (np.linalg.norm(v) + 1e-9)).astype("float32")


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(unit(a), unit(b)))


def calibrate(raw: float, genuine: float, impostor: float) -> float:
    """Raw cosine -> 0..1: 0 at the impostor level, 1 at her own level."""
    return float(min(1.0, max(0.0, (raw - impostor) / (genuine - impostor))))


# --- the voiceprint --------------------------------------------------------------------------
@dataclass(frozen=True)
class Voiceprint:
    model: str
    embedding: np.ndarray  # unit length
    genuine: float  # how well her own clips matched each other (leave one out)
    impostor: float  # how well other, reference voices matched her
    references: int  # how many reference voices were used (0 = the default was used: poorly calibrated)


def _b64(vector: np.ndarray) -> str:
    return base64.b64encode(np.asarray(vector, dtype="<f4").tobytes()).decode("ascii")


def encode_voiceprint(vp: Voiceprint) -> str:
    payload = {"v": VOICEPRINT_VERSION, "m": vp.model, "e": _b64(vp.embedding), "g": round(vp.genuine, 4),
               "i": round(vp.impostor, 4), "n": vp.references}
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode("ascii")


def decode_voiceprint(text: str) -> Voiceprint:
    if not isinstance(text, str) or not text or len(text) > MAX_VOICEPRINT_CHARS:
        raise BadVoiceprint("the voiceprint is empty or too large")
    try:
        payload = json.loads(base64.b64decode(text, validate=True))
        if payload["v"] != VOICEPRINT_VERSION:
            raise BadVoiceprint("this voiceprint is from a different version: enrol again")
        raw = base64.b64decode(payload["e"], validate=True)
        vector = np.frombuffer(raw, dtype="<f4").astype("float32")
        genuine, impostor, model = float(payload["g"]), float(payload["i"]), str(payload["m"])
        references = int(payload.get("n", 0))
    except BadVoiceprint:
        raise
    except (KeyError, TypeError, ValueError, binascii.Error, json.JSONDecodeError):
        raise BadVoiceprint("the voiceprint is not valid") from None
    if not (8 <= vector.size <= 4096) or not np.all(np.isfinite(vector)):
        raise BadVoiceprint("the voiceprint vector is not valid")
    if not all(math.isfinite(x) and -1.0 <= x <= 1.0 for x in (genuine, impostor)) or genuine <= impostor:
        raise BadVoiceprint("the voiceprint's calibration is not valid")
    return Voiceprint(model, unit(vector), genuine, impostor, references)


def build_voiceprint(model: str, clips: list[np.ndarray], references: list[np.ndarray]) -> Voiceprint:
    """From her reading clips' vectors and some other people's vectors.

    genuine  = how well each clip matches the average of the OTHER clips (so a clip is never scored against itself)
    impostor = how well the reference voices match her (a high percentile: the closer strangers count)
    Raises VoiceUnreliable if she does not clearly stand apart from the others.
    """
    if len(clips) < 2:
        raise ValueError("need at least two clips")
    vectors = [unit(c) for c in clips]
    centroid = unit(np.mean(vectors, axis=0))
    genuine = float(np.mean([
        cosine(v, np.mean([w for j, w in enumerate(vectors) if j != i], axis=0)) for i, v in enumerate(vectors)
    ]))
    others = [cosine(centroid, r) for r in references]
    if others:
        impostor = float(np.percentile(others, 75)) if len(others) >= 4 else float(max(others))
    else:
        impostor = config.SPEAKER_DEFAULT_IMPOSTOR
    if genuine < config.SPEAKER_MIN_GENUINE:
        raise VoiceUnreliable("her three clips do not sound like the same voice", genuine=genuine, impostor=impostor)
    if genuine - impostor < config.SPEAKER_MIN_SPREAD:
        raise VoiceUnreliable("her voice does not stand apart from other voices", genuine=genuine, impostor=impostor)
    return Voiceprint(model, centroid, genuine, impostor, len(others))


# --- reference voices ---------------------------------------------------------------------------
def load_reference_voices(path: Path, model: str = config.SPEAKER_MODEL_ID) -> list[np.ndarray]:
    """Vectors of other people, made at build time with the same model. Missing or mismatched file: none."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("model") != model:
            return []
        vectors = [np.frombuffer(base64.b64decode(v["emb"]), dtype="<f4").astype("float32") for v in data["voices"]]
    except (OSError, ValueError, KeyError, TypeError, binascii.Error):
        return []
    return [v for v in vectors if v.size >= 8 and np.all(np.isfinite(v))]


DEFAULT_REFERENCE_FILE = Path(__file__).resolve().parent / "data" / "reference_voices.json"


# --- the model ---------------------------------------------------------------------------------------
class SpeakerModel(Protocol):
    name: str

    def embed(self, audio: np.ndarray) -> np.ndarray: ...


class EcapaModel:
    """SpeechBrain's ECAPA-TDNN speaker model on the CPU. Needs the optional packages (requirements-speaker.txt)."""

    name = config.SPEAKER_MODEL_ID

    def __init__(self, classifier, torch_module) -> None:
        self._classifier = classifier
        self._torch = torch_module

    @classmethod
    def load(cls, source: str, savedir: Path) -> EcapaModel:
        import torch  # ImportError here just means the optional packages are not installed

        try:
            from speechbrain.inference.speaker import EncoderClassifier
        except ImportError:  # older SpeechBrain
            from speechbrain.pretrained import EncoderClassifier
        torch.set_num_threads(2)
        savedir.mkdir(parents=True, exist_ok=True)
        classifier = EncoderClassifier.from_hparams(source=source, savedir=str(savedir), run_opts={"device": "cpu"})
        return cls(classifier, torch)

    def embed(self, audio: np.ndarray) -> np.ndarray:
        torch = self._torch
        with torch.no_grad():
            vector = self._classifier.encode_batch(torch.from_numpy(audio).unsqueeze(0))
        return vector.squeeze().cpu().numpy().astype("float32")


# --- the service ---------------------------------------------------------------------------------------
Status = Literal["off", "not_started", "loading", "loaded", "fallback"]


class SpeakerService:
    def __init__(
        self,
        *,
        loader: Callable[[], SpeakerModel] | None = None,
        references: list[np.ndarray] | None = None,
        mode: str = "auto",
    ) -> None:
        self._loader = loader
        self.references = references or []
        self.mode = mode
        self.status: Status = "off" if mode == "off" else "not_started"
        self.error: str | None = None
        self._model: SpeakerModel | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speaker")
        self._inflight = 0

    @classmethod
    def from_settings(cls, settings: config.Settings) -> SpeakerService:
        savedir = settings.cache_dir / "speaker"
        return cls(
            loader=lambda: EcapaModel.load(config.SPEAKER_MODEL_SOURCE, savedir),
            references=load_reference_voices(DEFAULT_REFERENCE_FILE),
            mode=settings.speaker_mode,
        )

    @property
    def is_loaded(self) -> bool:
        return self.status == "loaded" and self._model is not None

    @property
    def health_state(self) -> Literal["loaded", "fallback"]:
        """What /health reports. Loading, off and failed all count as fallback: only a loaded model is "loaded"."""
        return "loaded" if self.is_loaded else "fallback"

    @property
    def model_name(self) -> str | None:
        return self._model.name if self._model else None

    async def load(self) -> None:
        """Download and load the model in a background thread. Never raises, never blocks the app starting."""
        if self.mode == "off" or self._loader is None or self.status in ("loading", "loaded"):
            return
        self.status = "loading"
        began = time.monotonic()
        try:
            self._model = await asyncio.to_thread(self._loader)
        except BaseException as exc:  # ImportError, no network, a version mismatch, anything
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            self.status = "fallback"
            self.error = f"{type(exc).__name__}: {str(exc)[:160]}"
            log.warning("speaker model not loaded, using language routing instead (%s)", self.error)
            return
        self.status = "loaded"
        self.error = None
        log.warning("speaker model loaded in %.1f s", time.monotonic() - began)  # warning level: shows up by default

    # -- embedding, with a time limit ------------------------------------------------------------
    def _finished(self, future: asyncio.Future) -> None:
        self._inflight = max(0, self._inflight - 1)
        if not future.cancelled():
            future.exception()  # read it, so a late failure is not reported as "never retrieved"

    async def embed_audio(self, audio: np.ndarray, timeout: float) -> np.ndarray:
        model = self._model
        if model is None or self.status != "loaded":
            raise SpeakerUnavailable("the speaker model is not loaded")
        if len(audio) < config.SPEAKER_MIN_AUDIO_SECONDS * SR:
            raise SpeakerUnavailable("the clip is too short to judge")
        if self._inflight >= config.SPEAKER_MAX_INFLIGHT:
            raise SpeakerUnavailable("the model is busy")
        self._inflight += 1
        future = asyncio.get_running_loop().run_in_executor(self._executor, model.embed, audio)
        future.add_done_callback(self._finished)  # runs when the thread really finishes, even if we gave up waiting
        try:
            raw = await asyncio.wait_for(asyncio.shield(future), timeout)
        except asyncio.TimeoutError:
            raise SpeakerUnavailable("the model took too long") from None
        except Exception as exc:
            raise SpeakerUnavailable(f"the model failed: {type(exc).__name__}") from None
        vector = np.asarray(raw, dtype="float32").ravel()
        if vector.size < 8 or not np.all(np.isfinite(vector)):
            raise SpeakerUnavailable("the model returned a bad vector")
        return vector

    async def embed(self, wav: bytes, timeout: float | None = None) -> np.ndarray:
        return await self.embed_audio(decode_wav(wav), config.SPEAKER_TIMEOUT_SECONDS if timeout is None else timeout)

    # -- enrolment and scoring ----------------------------------------------------------------------
    async def enroll(self, clips: list[bytes]) -> Voiceprint:
        """Her reading clips -> her voiceprint. Raises ClipTooShort, SpeakerAudioError, VoiceUnreliable or
        SpeakerUnavailable (then the caller carries on without a voiceprint)."""
        audio = [decode_wav(c) for c in clips]
        for a in audio:
            if len(a) < config.SPEAKER_ENROLL_MIN_SECONDS * SR:
                raise ClipTooShort(f"each reading clip must be at least {config.SPEAKER_ENROLL_MIN_SECONDS:g} seconds")
        deadline = config.SPEAKER_ENROLL_TIMEOUT_SECONDS
        vectors = [await self.embed_audio(a, deadline) for a in audio]
        assert self._model is not None
        return build_voiceprint(self._model.name, vectors, self.references)

    async def score(self, voiceprint: Voiceprint, wav: bytes, timeout: float | None = None) -> float:
        """The calibrated 0..1 score of this clip against her voiceprint."""
        if voiceprint.model != self.model_name:
            raise BadVoiceprint("this voiceprint was made with a different model: enrol again")
        vector = await self.embed(wav, timeout)
        return calibrate(cosine(vector, voiceprint.embedding), voiceprint.genuine, voiceprint.impostor)


# --- the judge the ride uses -----------------------------------------------------------------------------
class SpeakerVoiceJudge:
    """Decides who is speaking. Uses her voice when it can; otherwise, automatically, the language.

    Score at or above the top of the unclear band (0.75): her.
    Below the bottom of the band (0.60): not her, so the driver.
    In the band: the language decides, and the score is still passed on so the strict checks (wake 0.75,
    cancel 0.80) can refuse while a stressed safe phrase (0.60) still counts.
    """

    def __init__(self, service: SpeakerService, voiceprint: Voiceprint | None, fallback: VoiceJudge | None = None) -> None:
        self._service = service
        self._voiceprint = voiceprint
        self._fallback = fallback or LanguageRoutingJudge()
        self.last_fallback_reason: str | None = None

    async def judge(self, wav: bytes, heard: Transcript) -> VoiceResult:
        if self._voiceprint is None or not self._service.is_loaded:
            return await self._fallback.judge(wav, heard)
        try:
            score = await self._service.score(self._voiceprint, wav)
        except (SpeakerUnavailable, SpeakerAudioError, BadVoiceprint) as exc:
            self.last_fallback_reason = str(exc)
            return await self._fallback.judge(wav, heard)
        low, high = config.UNCLEAR_BAND
        if score >= high:
            return VoiceResult("you", score)
        if score >= low:
            by_language = await self._fallback.judge(wav, heard)
            return VoiceResult(by_language.speaker, score)
        return VoiceResult("driver", score)

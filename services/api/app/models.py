"""Pydantic copy of the API contract (PRD section 9).

Deepak mirrors this in apps/web/lib/contract.ts. Change event or field names only after
agreeing in chat, then update the PRD first.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProviderState = Literal["ok", "key_not_set", "error"]  # "ok" = key present (not verified)
Codec = Literal["wav", "mp3"]
Voice = Literal["cloned", "neutral"]


# --- REST ----------------------------------------------------------------
class Providers(BaseModel):
    sarvam: ProviderState
    wispr: ProviderState
    telegram: ProviderState
    speaker_model: Literal["loaded", "fallback"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    alerts_mode: Literal["mock", "telegram"]
    stt_provider: Literal["sarvam", "wispr", "wispr_then_sarvam"]
    providers: Providers


class EnrollResponse(BaseModel):
    voiceprint: str | None = None
    voice_id: str | None = None  # always null: no voice is saved at the speech provider
    cloning: Literal["ok", "unavailable"] = "unavailable"
    voice_sample: str | None = None  # base64 WAV (about 10 s) to keep on her device and send back in /ride/start
    # ok: voiceprint made. unreliable: her readings could not make a reliable one, so rides fall back to language
    # routing (setup still goes through). unavailable: no speaker model at the moment.
    voice_check: Literal["ok", "unreliable", "unavailable"] = "unavailable"


class PhrasesResponse(BaseModel):
    accepted: bool
    wake_text: str | None = None
    safe_text: str | None = None
    end_text: str | None = None  # only when she recorded an end phrase
    reason: Literal["too_short", "too_similar", "not_consistent"] | None = None
    field: Literal["wake", "safe", "end"] | None = None  # which phrase to record again (when not accepted)
    message: str | None = None  # a plain sentence to show her; never contains what she said


class PlateReadRequest(BaseModel):
    audio_b64: str  # a short WAV of her saying the number plate


class PlateReadResponse(BaseModel):
    plate: str | None = None  # "KA05AB1234", or null when no plate could be made of what she said


class WakeCheckRequest(BaseModel):
    audio_b64: str
    wake_text: str
    voiceprint: str | None = None


class WakeCheckResponse(BaseModel):
    matched: bool
    similarity: float | None = None
    text_score: int


class Contact(BaseModel):
    label: str


class LatLng(BaseModel):
    lat: float
    lng: float


class RideStartRequest(BaseModel):
    language: Literal["hi-IN", "en-IN", "kn-IN"] = "hi-IN"
    contacts: list[Contact] = Field(default_factory=list)
    wake_text: str
    safe_text: str
    end_text: str | None = None  # her own end-of-ride phrase; without it the built-in words end the ride
    voiceprint: str | None = None
    voice_id: str | None = None
    voice_sample: str | None = None  # her cloning sample from /setup/enroll; used only with clone_consent
    clone_consent: bool = False  # she ticked the consent box in setup
    plate: str
    origin: LatLng
    driver_language: Literal["kn-IN"] = "kn-IN"


class Announcement(BaseModel):
    audio_b64: str
    codec: Codec
    voice: Voice = "neutral"
    label: str = "Hera"


class RideStartResponse(BaseModel):
    ride_id: str
    ws_url: str
    announcement: Announcement | None = None


class RideEndRequest(BaseModel):
    ride_id: str


class AlertSummary(BaseModel):
    ts: float
    kind: str
    detail: str


class RideEndResponse(BaseModel):
    fare_locked: int | None = None
    duration_s: int
    alerts: list[AlertSummary] = Field(default_factory=list)


class ComplaintRequest(BaseModel):
    ride_id: str
    text: str


class ComplaintResponse(BaseModel):
    kannada: str
    english: str


# --- WebSocket: client -> server ----------------------------------------
class UtteranceEvent(BaseModel):
    type: Literal["utterance"] = "utterance"
    seq: int
    ts: float
    source: Literal["vad", "hold"] = "vad"
    audio_b64: str  # 16 kHz mono 16-bit WAV


class LocationEvent(BaseModel):
    type: Literal["location"] = "location"
    lat: float
    lng: float
    ts: float


class SimulateEvent(BaseModel):
    type: Literal["simulate"] = "simulate"
    kind: Literal["detour", "long_stop"]


class PingEvent(BaseModel):
    type: Literal["ping"] = "ping"


# --- WebSocket: server -> client ----------------------------------------
class TranscriptEvent(BaseModel):
    type: Literal["transcript"] = "transcript"
    id: str
    speaker: Literal["you", "driver", "unknown"]
    text: str
    translation: str | None = None
    lang: str
    ts: float


class PlayAudioEvent(BaseModel):
    type: Literal["play_audio"] = "play_audio"
    id: str
    audio_b64: str
    codec: Codec
    voice: Voice
    label: str = "Translated · AI voice"
    target: Literal["speaker", "earphone"] = "speaker"


class FareEvent(BaseModel):
    type: Literal["fare"] = "fare"
    state: Literal["quoted", "locked", "disputed"]
    meter: int
    quoted: int | None = None
    # Only when the place she named was found on the map (so the app can name it, and not a hard-coded demo place).
    destination: str | None = None
    distance_km: float | None = None


class RouteAlertEvent(BaseModel):
    type: Literal["route_alert"] = "route_alert"
    kind: Literal["detour", "long_stop"]
    state: Literal["asking", "ok", "escalating"]


class AskUserEvent(BaseModel):
    type: Literal["ask_user"] = "ask_user"
    id: str
    prompt_text: str
    audio_b64: str | None = None
    codec: Codec | None = None


class Chip(BaseModel):
    label: str
    kannada_audio_b64: str | None = None
    codec: Codec | None = None


class ChipsEvent(BaseModel):
    type: Literal["chips"] = "chips"
    items: list[Chip]


class SosStateEvent(BaseModel):
    """Log only. The frontend must NEVER render this on the Ride screen."""

    type: Literal["sos_state"] = "sos_state"
    state: Literal["armed", "alerting", "countdown", "simulated_112", "cancelled"]


class StatusEvent(BaseModel):
    type: Literal["status"] = "status"
    providers: dict[str, str]


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str

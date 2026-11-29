"""Hera API. Starts with no keys: every provider reports "key_not_set" instead of crashing."""

from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import config
from .alerts import AlertSink
from .cloning import check_reference
from .config import Settings, load_settings
from .demo_script import player_format
from .models import (
    Announcement,
    ErrorEvent,
    HealthResponse,
    LocationEvent,
    Providers,
    RideEndRequest,
    RideEndResponse,
    RideStartRequest,
    RideStartResponse,
    SimulateEvent,
    UtteranceEvent,
)
from .phrases import normalize
from .places import OpenStreetMapPlaces, PlaceFinder
from .ride import Ride, RideConfig
from .setup import build_router
from .speaker import BadVoiceprint, SpeakerService, SpeakerVoiceJudge, decode_voiceprint
from .speech import SpeechService
from .telegram_alerts import TelegramAlerts, build_alert_sink, effective_alerts_mode, telegram_ready
from .usage import UsageLimits, check_access_code, client_id, max_utterances_per_ride


async def _ticker() -> None:
    """Every second, advance every ride's alarm countdown and question timeouts.

    This runs on the server whether or not the phone is still connected, so a dropped connection
    never stops an alarm that is already counting down.
    """
    while True:
        await asyncio.sleep(config.TICK_SECONDS)
        now = time.time()
        for ride_id, ride in list(app.state.rides.items()):
            try:
                ride.publish(await ride.tick(now))
            except Exception:  # one bad ride must never stop the ticker
                pass
            if ride.expired(now):
                app.state.rides.pop(ride_id, None)
                app.state.utterances.pop(ride_id, None)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_ticker())
    # The speaker model downloads and loads in the background: the app is up and answering straight away,
    # and uses language routing until the model is ready.
    speaker_task = asyncio.create_task(get_speaker().load())
    try:
        yield
    finally:
        for background in (task, speaker_task):
            background.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await background
        speech = app.state.speech
        if speech is not None:
            await speech.client.aclose()
        sink = app.state.alerts
        if sink is not None and hasattr(sink, "aclose"):
            await sink.aclose()
        places = app.state.places
        if places is not None and hasattr(places, "aclose"):
            await places.aclose()


# The app's own log lines (hera.*) must show up in `docker logs`. They hold numbers and codes only, never what
# anyone said (PRD section 7).
_log = logging.getLogger("hera")
if not _log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
    _log.addHandler(_handler)
    _log.setLevel(logging.INFO)


app = FastAPI(title="Hera API", version="0.2.0", lifespan=lifespan)
app.state.rides = {}  # ride_id -> Ride (in memory only: no database)
app.state.alerts = None  # built on first use: Telegram only if asked for and ready, otherwise the mock
app.state.speech = None  # built on first use from the environment
app.state.speaker = None  # the speaker model: loads in the background after startup
app.state.places = None  # the OpenStreetMap lookup: built on first use (off when PLACES_LOOKUP=off)
app.state.usage = UsageLimits()  # hourly caps per address and overall (usage.py); memory only
app.state.utterances = {}  # ride_id -> sentences handled so far, for the per-ride cap

_settings = load_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_speech() -> SpeechService:
    if app.state.speech is None:
        app.state.speech = SpeechService.from_settings(load_settings())
    return app.state.speech


def get_speaker() -> SpeakerService:
    if app.state.speaker is None:
        app.state.speaker = SpeakerService.from_settings(load_settings())
    return app.state.speaker


def get_places() -> PlaceFinder | None:
    """None means every ride uses the demo route (PLACES_LOOKUP=off)."""
    if not config.places_lookup_enabled():
        return None
    if app.state.places is None:
        app.state.places = OpenStreetMapPlaces()
    return app.state.places


def get_alerts() -> AlertSink:
    if app.state.alerts is None:
        app.state.alerts = build_alert_sink(load_settings())
    return app.state.alerts


def alerts_mode(s: Settings) -> str:
    """What alerts really do: "telegram" only if a Telegram sink is in use (or would be built), else "mock"."""
    sink = app.state.alerts
    if sink is not None:
        return "telegram" if isinstance(sink, TelegramAlerts) else "mock"
    return effective_alerts_mode(s)


def telegram_state(s: Settings) -> str:
    if not s.telegram_bot_token:
        return "key_not_set"
    if s.alerts_mode == "telegram" and not telegram_ready(s):
        return "error"  # a token but no chat to send to, so alerts fall back to the mock
    sink = app.state.alerts
    if isinstance(sink, TelegramAlerts) and sink.last_ok is False:
        return "error"  # the last delivery failed everywhere
    return "ok"


def provider_status(s: Settings) -> Providers:
    """Report whether each provider is configured. "ok" means a key is present, not that it was verified."""
    return Providers(
        sarvam="ok" if s.sarvam_api_key else "key_not_set",
        wispr="ok" if s.wispr_api_key else "key_not_set",
        telegram=telegram_state(s),  # type: ignore[arg-type]
        speaker_model=app.state.speaker.health_state if app.state.speaker is not None else "fallback",
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = load_settings()
    return HealthResponse(
        alerts_mode=alerts_mode(s),  # type: ignore[arg-type]  # the mode alerts really use, not just the setting
        stt_provider=s.stt_provider,  # type: ignore[arg-type]
        providers=provider_status(s),
    )


@app.get("/demo/ride")
def demo_ride() -> dict:
    """Scripted demo ride. Works with no keys; audio files come from /demo/audio."""
    script = load_settings().demo_dir / "script.json"
    if not script.is_file():
        raise HTTPException(status_code=404, detail="demo script not found")
    data = player_format(json.loads(script.read_text(encoding="utf-8")))
    data["audio_base_url"] = "/demo/audio"
    return data


_audio_dir = _settings.demo_dir / "audio"
if _audio_dir.is_dir():
    app.mount("/demo/audio", StaticFiles(directory=_audio_dir), name="demo-audio")


async def _not_implemented() -> None:
    raise HTTPException(status_code=501, detail="not implemented yet")


def guard_setup(request: Request) -> None:
    """Setup checks call the speech provider, so they need the access code (if one is set) and have an hourly cap."""
    check_access_code(request)
    app.state.usage.check_setup_call(client_id(request))


def guard_ride_start(request: Request) -> None:
    """Starting a live ride is the expensive step: access code, then the per-address, overall and concurrent caps."""
    check_access_code(request)
    live = sum(1 for r in app.state.rides.values() if r.ended_at is None)
    app.state.usage.check_ride_start(client_id(request), live)


# The setup screen: /setup/enroll, /setup/phrases, /wake/check (see setup.py)
app.include_router(build_router(get_speech, get_speaker), dependencies=[Depends(guard_setup)])

# Contract endpoints (PRD section 9) still to be built.
for _method, _path in [
    ("POST", "/ride/complaint"),
]:
    app.add_api_route(_path, _not_implemented, methods=[_method])


# --- rides ------------------------------------------------------------------
def _ws_url(request: Request, ride_id: str) -> str:
    proxied_https = request.headers.get("x-forwarded-proto", "") == "https"
    scheme = "wss" if request.url.scheme == "https" or proxied_https else "ws"
    host = request.headers.get("host", request.url.netloc)
    return f"{scheme}://{host}/ws/ride?ride_id={ride_id}"


def _clone_sample(body: RideStartRequest) -> bytes | None:
    """Her cloning sample: used only with her consent, and only if it is a usable clip. Anything else (no consent,
    damaged, too short) just means the neutral voice; it never stops a ride from starting."""
    if not (body.clone_consent and body.voice_sample):
        return None
    try:
        return check_reference(base64.b64decode(body.voice_sample, validate=True))
    except (binascii.Error, ValueError):
        return None


@app.post("/ride/start", response_model=RideStartResponse, dependencies=[Depends(guard_ride_start)])
async def ride_start(body: RideStartRequest, request: Request) -> RideStartResponse:
    for name in ("wake_text", "safe_text", "end_text"):
        value = getattr(body, name)
        if value is None and name == "end_text":
            continue  # her own end phrase is optional
        if len(normalize(value).split()) < config.PHRASE_MIN_WORDS:
            raise HTTPException(status_code=422, detail=f"{name} must be at least {config.PHRASE_MIN_WORDS} words")

    ride_id = f"r_{uuid.uuid4().hex[:8]}"
    cfg = RideConfig(
        ride_id=ride_id,
        language=body.language,
        plate=body.plate,
        wake_text=body.wake_text,
        safe_text=body.safe_text,
        end_text=body.end_text,
        voice_sample=_clone_sample(body),
        contacts=tuple(c.label for c in body.contacts),
        origin=(body.origin.lat, body.origin.lng),
    )
    voice = None  # None = language routing
    speaker = get_speaker()
    if body.voiceprint and speaker.is_loaded:
        try:
            voice = SpeakerVoiceJudge(speaker, decode_voiceprint(body.voiceprint))
        except BadVoiceprint:
            voice = None  # a stale or broken voiceprint must never stop a ride from starting
    ride = Ride(cfg, get_speech(), get_alerts(), voice=voice, places=get_places())
    events = await ride.start()
    app.state.rides[ride_id] = ride

    announcement = None
    for event in events:
        if event["type"] == "play_audio":  # delivered here, so it must not be played again over the socket
            announcement = Announcement(
                audio_b64=event["audio_b64"], codec=event["codec"], voice=event["voice"], label=event["label"]
            )
    ride.publish([e for e in events if e["type"] != "play_audio"])
    return RideStartResponse(ride_id=ride_id, ws_url=_ws_url(request, ride_id), announcement=announcement)


@app.post("/ride/end", response_model=RideEndResponse)
async def ride_end(body: RideEndRequest) -> RideEndResponse:
    ride = app.state.rides.get(body.ride_id)
    if ride is None:
        raise HTTPException(status_code=404, detail="unknown ride")
    await ride.end_ride()
    return ride.summary()


@app.websocket("/ws/ride")
async def ws_ride(ws: WebSocket, ride_id: str | None = None) -> None:
    await ws.accept()
    s = load_settings()
    await ws.send_json({"type": "status", "providers": provider_status(s).model_dump()})

    ride: Ride | None = app.state.rides.get(ride_id) if ride_id else None
    if ride is None:
        await ws.send_json(ErrorEvent(code="unknown_ride", message="start a ride first (POST /ride/start)").model_dump())
        await ws.close(code=1008)
        return

    async def sender() -> None:
        while True:
            await ws.send_json(await ride.next_event())

    send_task = asyncio.create_task(sender())
    try:
        while True:
            try:
                message = await ws.receive_json()
            except ValueError:
                ride.publish([ErrorEvent(code="bad_message", message="expected JSON").model_dump()])
                continue
            kind = message.get("type") if isinstance(message, dict) else None
            try:
                if kind == "utterance":
                    heard = app.state.utterances.get(ride_id, 0) + 1
                    app.state.utterances[ride_id] = heard
                    cap = max_utterances_per_ride()
                    if cap and heard > cap:  # a ride this long is a script, not a person: stop spending on it
                        ride.publish([ErrorEvent(code="rate_limited", message="This ride has reached its limit.").model_dump()])
                        continue
                    ride.publish(await ride.handle_utterance(UtteranceEvent.model_validate(message)))
                elif kind == "location":
                    loc = LocationEvent.model_validate(message)
                    ride.publish(await ride.handle_location(loc.lat, loc.lng, loc.ts))
                elif kind == "simulate":
                    ride.publish(await ride.handle_simulate(SimulateEvent.model_validate(message).kind))
                elif kind == "ping":
                    continue
                else:
                    ride.publish([ErrorEvent(code="unknown_type", message=f"unknown message type: {kind!r}").model_dump()])
            except ValidationError as exc:
                ride.publish([ErrorEvent(code="bad_message", message=str(exc.errors()[0]["msg"])).model_dump()])
    except WebSocketDisconnect:
        pass  # the ride, and any alarm countdown, keeps running on the server
    finally:
        send_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await send_task

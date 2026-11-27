"""Hera API. Starts with no keys: every provider reports "key_not_set" instead of crashing."""

from __future__ import annotations

import json

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import Settings, load_settings
from .models import HealthResponse, Providers

app = FastAPI(title="Hera API", version="0.1.0")

_settings = load_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


def provider_status(s: Settings) -> Providers:
    """Report whether each provider is configured. "ok" means a key is present, not that it was verified."""
    return Providers(
        sarvam="ok" if s.sarvam_api_key else "key_not_set",
        wispr="ok" if s.wispr_api_key else "key_not_set",
        telegram="ok" if s.telegram_bot_token else "key_not_set",
        speaker_model="fallback",  # becomes "loaded" once speaker verification is wired in
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = load_settings()
    return HealthResponse(
        alerts_mode=s.alerts_mode,  # type: ignore[arg-type]
        stt_provider=s.stt_provider,  # type: ignore[arg-type]
        providers=provider_status(s),
    )


@app.get("/demo/ride")
def demo_ride() -> dict:
    """Scripted demo ride. Works with no keys; audio files come from /demo/audio."""
    script = load_settings().demo_dir / "script.json"
    if not script.is_file():
        raise HTTPException(status_code=404, detail="demo script not found")
    data = json.loads(script.read_text(encoding="utf-8"))
    data["audio_base_url"] = "/demo/audio"
    return data


_audio_dir = _settings.demo_dir / "audio"
if _audio_dir.is_dir():
    app.mount("/demo/audio", StaticFiles(directory=_audio_dir), name="demo-audio")


async def _not_implemented() -> None:
    raise HTTPException(status_code=501, detail="not implemented yet")


# Contract endpoints (PRD section 9) still to be built.
for _method, _path in [
    ("POST", "/setup/enroll"),
    ("POST", "/setup/phrases"),
    ("POST", "/wake/check"),
    ("POST", "/ride/start"),
    ("POST", "/ride/end"),
    ("POST", "/ride/complaint"),
]:
    app.add_api_route(_path, _not_implemented, methods=[_method])


@app.websocket("/ws/ride")
async def ws_ride(ws: WebSocket, ride_id: str | None = None) -> None:
    await ws.accept()
    s = load_settings()
    await ws.send_json({"type": "status", "providers": provider_status(s).model_dump()})
    try:
        while True:
            try:
                message = await ws.receive_json()
            except ValueError:
                await ws.send_json(
                    {"type": "error", "code": "bad_message", "message": "expected JSON"}
                )
                continue
            if message.get("type") == "ping":
                continue
            await ws.send_json(
                {
                    "type": "error",
                    "code": "not_implemented",
                    "message": "ride pipeline not implemented yet",
                }
            )
    except WebSocketDisconnect:
        pass

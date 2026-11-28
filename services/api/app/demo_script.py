"""The demo ride: a scripted ride the frontend can play with no keys, no microphone and no audio.

demo/script.json is a list of timed entries (`at` = seconds from the start). Each entry is exactly one of:
  * event   : a server event, in exactly the shape the live WebSocket sends it (the contract in the PRD,
              section 9). The frontend feeds it to the same code that handles live events.
  * caption : what Hera would SAY, as text. The live server sends these as `play_audio` events with audio;
              the text-only demo has no audio, so the frontend shows the text instead. Later an `audio_url`
              can be filled in without changing anything else.
  * summary : the end-of-ride summary (what POST /ride/end returns).

The silent alarm appears only as `sos_state` events (a log, never shown on the Ride screen), exactly like
the live server.

validate_demo_script() checks a script against the contract; the tests run it on the committed script.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import (
    AskUserEvent,
    ChipsEvent,
    ErrorEvent,
    FareEvent,
    PlayAudioEvent,
    RideEndResponse,
    RouteAlertEvent,
    SosStateEvent,
    StatusEvent,
    TranscriptEvent,
)

SERVER_EVENT_MODELS = {
    "transcript": TranscriptEvent,
    "play_audio": PlayAudioEvent,
    "fare": FareEvent,
    "route_alert": RouteAlertEvent,
    "ask_user": AskUserEvent,
    "chips": ChipsEvent,
    "sos_state": SosStateEvent,
    "status": StatusEvent,
    "error": ErrorEvent,
}


class Caption(BaseModel):
    """What Hera says, as text. Mirrors a `play_audio` event minus the audio."""

    model_config = ConfigDict(extra="forbid")

    id: str
    speaker: Literal["hera", "you", "driver"]  # whose words these are (for a translation: the original speaker)
    lang: str
    text: str
    label: str
    target: Literal["speaker", "earphone"]
    voice: Literal["neutral", "cloned"]
    audio_url: str | None = None  # filled in once the demo audio exists


class DemoEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: float = Field(ge=0)
    event: dict | None = None
    caption: Caption | None = None
    summary: RideEndResponse | None = None

    @model_validator(mode="after")
    def exactly_one_kind(self) -> DemoEntry:
        kinds = [name for name in ("event", "caption", "summary") if getattr(self, name) is not None]
        if len(kinds) != 1:
            raise ValueError(f"an entry must be exactly one of event, caption or summary (found {kinds or 'none'})")
        if self.event is not None:
            model = SERVER_EVENT_MODELS.get(self.event.get("type"))
            if model is None:
                raise ValueError(f"unknown event type: {self.event.get('type')!r}")
            model.model_validate(self.event)
            extra, missing = set(self.event) - set(model.model_fields), set(model.model_fields) - set(self.event)
            if extra or missing:  # the live server always sends every field
                raise ValueError(f"{self.event['type']} event fields differ from the contract (extra {extra}, missing {missing})")
        return self


class DemoRideInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ride_id: str
    language: str
    plate: str
    origin_name: str
    destination_name: str


class DemoScript(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    description: str
    note: str | None = None
    ride: DemoRideInfo
    duration_s: float
    events: list[DemoEntry]


def player_format(data: dict) -> dict:
    """The script as the frontend player wants it. `events` holds ONLY `{at, event}` entries (server events the player
    feeds to the same code as live events); the text of what Hera would say goes to `captions` (`{at, ...caption}`)
    and the ride summary to `summary` (`{at, ...summary}`). Nothing is lost and the order is by `at`."""
    entries = data["events"]
    served = {k: v for k, v in data.items() if k != "events"}
    served["events"] = [e for e in entries if "event" in e]
    served["captions"] = [{"at": e["at"], **e["caption"]} for e in entries if "caption" in e]
    summaries = [{"at": e["at"], **e["summary"]} for e in entries if "summary" in e]
    served["summary"] = summaries[0] if summaries else None
    return served


def validate_demo_script(data: dict) -> DemoScript:
    """Raises pydantic.ValidationError if the script does not follow the contract."""
    return DemoScript.model_validate(data)

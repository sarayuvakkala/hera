"""Where silent-alarm alerts go.

The ride logic only talks to the AlertSink interface. MockAlerts (the default) records everything
in memory and sends nothing, so the whole alarm works with no keys. A Telegram sink is the next step.

112 is ALWAYS simulated: the "112 message" goes to a dispatcher channel (a demo chat), never to a
real emergency number, and never out loud in the auto.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

REASONS = {
    "safe_phrase": "she said her secret safe phrase",
    "help": "she said 'Hera help'",
    "route:detour": "the auto left the route and she did not say she is OK",
    "route:long_stop": "the auto stopped for a long time and she did not say she is OK",
}


class AlertDeliveryError(Exception):
    """An alert could not be delivered anywhere. The ride logs it; it never stops the alarm."""


@dataclass(frozen=True)
class SosInfo:
    ride_id: str
    reason: str  # "safe_phrase" | "help" | "route:detour" | "route:long_stop"
    plate: str
    language: str  # her language, e.g. "hi-IN"
    at: float
    location: tuple[float, float] | None = None
    rider_name: str | None = None
    contacts: tuple[str, ...] = ()


def maps_link(location: tuple[float, float] | None) -> str | None:
    if location is None:
        return None
    return f"https://maps.google.com/?q={location[0]:.5f},{location[1]:.5f}"


def family_message(info: SosInfo) -> str:
    who = info.rider_name or "A Hera rider"
    reason = REASONS.get(info.reason, info.reason)
    where = maps_link(info.location) or "not available"
    return (
        f"Hera alert: {who} may need help in auto {info.plate}. "
        f"Why: {reason}. Last known location: {where}."
    )


class AlertSink(Protocol):
    async def family_alert(self, info: SosInfo) -> None: ...

    async def family_cancelled(self, info: SosInfo) -> None: ...

    async def location_update(self, info: SosInfo, location: tuple[float, float]) -> None: ...

    async def dispatch_112(
        self, info: SosInfo, messages: dict[str, str], audio: dict[str, bytes | None]
    ) -> None: ...


@dataclass(frozen=True)
class AlertRecord:
    kind: Literal["family_alert", "family_cancelled", "location_update", "simulated_112"]
    ride_id: str
    at: float
    reason: str
    text: str
    messages: dict[str, str] = field(default_factory=dict)  # simulated_112: language -> text
    audio_languages: tuple[str, ...] = ()  # simulated_112: languages that have audio


class MockAlerts:
    """Records alerts in memory. Nothing leaves the server."""

    def __init__(self) -> None:
        self.records: list[AlertRecord] = []

    def of_kind(self, kind: str) -> list[AlertRecord]:
        return [r for r in self.records if r.kind == kind]

    async def family_alert(self, info: SosInfo) -> None:
        self.records.append(AlertRecord("family_alert", info.ride_id, info.at, info.reason, family_message(info)))

    async def family_cancelled(self, info: SosInfo) -> None:
        text = f"Hera: the earlier alert for auto {info.plate} was cancelled by the rider."
        self.records.append(AlertRecord("family_cancelled", info.ride_id, info.at, info.reason, text))

    async def location_update(self, info: SosInfo, location: tuple[float, float]) -> None:
        self.records.append(
            AlertRecord("location_update", info.ride_id, info.at, info.reason, maps_link(location) or "")
        )

    async def dispatch_112(
        self, info: SosInfo, messages: dict[str, str], audio: dict[str, bytes | None]
    ) -> None:
        self.records.append(
            AlertRecord(
                "simulated_112",
                info.ride_id,
                info.at,
                info.reason,
                messages.get("en-IN", ""),
                messages=dict(messages),
                audio_languages=tuple(lang for lang, data in audio.items() if data),
            )
        )

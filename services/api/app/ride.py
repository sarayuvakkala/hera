"""The ride state machine: what Hera does with each thing she (or the driver) says.

For every utterance, in this order (PRD section 9):
  1. drop it if it just echoes what Hera played;
  2. the silent alarm: her safe phrase or "Hera help"        -> alert family, start a 20 s countdown;
  3. "Hera cancel" while the countdown runs                  -> cancel (only in her voice);
  4. wake / end-ride phrases; then a yes/no if a question is waiting; otherwise translate and speak.

Guarantees worth protecting:
  * The alarm is SILENT. It emits only `sos_state` events (the app logs them, never shows them on the
    Ride screen) and nothing is translated, spoken or shown to the driver.
  * The countdown is driven by tick(), which the server calls every second whether or not the phone is
    still connected. Losing the connection never stops the 112 message.
  * The alarm does not depend on speech services: if text-to-speech is down, the alert still goes out.
  * 112 is always simulated; the message goes to the AlertSink, never out loud in the auto.

Stand-ins (to be replaced): who is speaking comes from a VoiceJudge. Until speaker verification is built
it routes by language (Hindi/English = her, Kannada = the driver), so "her voice" is not really checked.
Cloned voices are not built either: translations use the neutral voice.
"""

from __future__ import annotations

import asyncio
import logging
import base64
import binascii
import math
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Awaitable, Callable, Literal, Protocol

from rapidfuzz import fuzz

from . import config
from .alerts import AlertDeliveryError, AlertSink, SosInfo
from .fare import decide_fare, meter_fare, parse_amount, route_fare
from .destination import could_be_destination
from .matching import addressed_to_hera, check_sos, detect_command, is_wake, matches_phrase, parse_yes_no, phrase_score, sound_score
from .mock_route import MOCK_ROUTE
from .models import (
    AlertSummary,
    AskUserEvent,
    ErrorEvent,
    FareEvent,
    PlayAudioEvent,
    RideEndResponse,
    RouteAlertEvent,
    SosStateEvent,
    TranscriptEvent,
    UtteranceEvent,
)
from .places import PlaceFinder, PlacesUnavailable, Trip
from .phrases import (
    LANGUAGE_NAMES,
    SYSTEM_LINES,
    UNNAMED_RIDER,
    match_fixed_phrase,
    normalize,
    render,
    spoken_location,
    spoken_plate,
)
from .route import Point, Polyline, RouteWatcher
from .speech import Audio, SpeechError, Transcript, Translation

log = logging.getLogger("hera.ride")  # numbers and kinds only: never what anyone said
HI, EN, KN = "hi-IN", "en-IN", "kn-IN"
HERA_LABEL = "Hera"
TRANSLATED_LABEL = "Translated · AI voice"
END_TRIGGERS = (
    "ride khatam", "ride khatm", "ride end", "end ride", "ride over", "ride samapt",
    "राइड खत्म", "राइड खतम", "राइड समाप्त",
)
MAX_FARE_ANSWER_WORDS = 3  # a longer sentence is conversation, not an answer to "is the fare OK?"
MAX_ROUTE_ANSWER_WORDS = 4


# --- Who is speaking --------------------------------------------------------
@dataclass(frozen=True)
class VoiceResult:
    speaker: Literal["you", "driver", "unknown"]
    similarity: float | None = None  # None = not measured (language routing only)


class VoiceJudge(Protocol):
    async def judge(self, wav: bytes, heard: Transcript) -> VoiceResult: ...


class LanguageRoutingJudge:
    """Stand-in until speaker verification exists: Hindi/English is her, Kannada is the driver."""

    def __init__(self, rider_languages: tuple[str, ...] = (HI, EN), driver_language: str = KN) -> None:
        self._rider = rider_languages
        self._driver = driver_language

    async def judge(self, wav: bytes, heard: Transcript) -> VoiceResult:
        if heard.language in self._rider:
            return VoiceResult("you")
        if heard.language == self._driver:
            return VoiceResult("driver")
        return VoiceResult("unknown")


class SpeechLike(Protocol):
    async def transcribe(self, wav: bytes) -> Transcript: ...
    async def translate(self, text: str, source_lang: str, target_lang: str) -> Translation: ...
    async def transliterate(self, text: str, source_lang: str, target_lang: str) -> str: ...
    async def speak(self, text: str, lang: str, *, cacheable: bool = False) -> Audio: ...
    async def speak_translation(self, translation: Translation) -> Audio: ...
    async def speak_cloned(self, translation: Translation, reference: bytes) -> Audio: ...
    @property
    def can_clone(self) -> bool: ...
    async def speak_system_line(self, key: str, lang: str) -> Audio: ...


# --- State ------------------------------------------------------------------
class RideState(str, Enum):
    IDLE = "idle"  # created, waiting for her wake phrase
    RIDING = "riding"
    ENDED = "ended"


@dataclass(frozen=True)
class RideConfig:
    ride_id: str
    language: str  # her language: hi-IN or en-IN
    plate: str
    wake_text: str
    safe_text: str
    contacts: tuple[str, ...] = ()
    origin: Point | None = None
    rider_name: str | None = None
    end_text: str | None = None  # her own end-of-ride phrase (optional)
    voice_sample: bytes | None = None  # her cloning reference (needs her consent); None = neutral voice


@dataclass
class FareState:
    stage: Literal["none", "quoted", "disputed", "locked"] = "none"
    meter: int | None = None
    quoted: int | None = None
    agreed: int | None = None


@dataclass
class _Pending:
    id: str
    kind: Literal["route_check", "fare_confirm", "fare_dispute"]
    deadline: float | None = None
    route_kind: Literal["detour", "long_stop"] | None = None
    extensions: int = 0  # route_check: times she was given more time because she was speaking
    confirmed: set[str] = field(default_factory=set)  # fare_confirm: who said yes
    quoted: int | None = None  # fare_dispute: what the driver asked for


@dataclass
class _Sos:
    info: SosInfo
    countdown_until: float
    phase: Literal["countdown", "fired", "cancelled"] = "countdown"


def _ev(model) -> dict:
    return model.model_dump()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class Ride:
    def __init__(
        self,
        cfg: RideConfig,
        speech: SpeechLike,
        alerts: AlertSink,
        *,
        voice: VoiceJudge | None = None,
        route: Polyline = MOCK_ROUTE,
        places: PlaceFinder | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.cfg = cfg
        self.speech = speech
        self.alerts = alerts
        self.voice = voice or LanguageRoutingJudge()
        # The demo route, begun from where she really is (a rider far from Koramangala would otherwise be "off the route"
        # from the first second). Only a route we were given is left alone.
        self.route = route.shifted_to(cfg.origin) if route is MOCK_ROUTE and cfg.origin is not None else route
        self.places = places  # None = every ride uses the demo route
        self.trip: Trip | None = None  # where she is really going, once her words were found on the map
        self._dest_misses = 0
        self.clock = clock

        self.state = RideState.IDLE
        self.fare = FareState()
        self.last_location: Point | None = cfg.origin
        self.started_at: float | None = None
        self.ended_at: float | None = None
        self.arrived = False
        self.alert_log: list[AlertSummary] = []

        # With the map lookup on, detours are watched only once the real route is known (she has named the place):
        # before that there is no route to be "off". With it off (tests, offline demo) the demo route is watched.
        self._watcher = RouteWatcher(self.route if places is None else None, stop_arm_m=config.LONG_STOP_ARM_M)
        self._route_ts: float | None = None  # the latest GPS timestamp (the watcher runs on that clock)
        self._pending: dict[str, _Pending] = {}
        self._trace: tuple[str, str, VoiceResult | None] | None = None  # (where the last utterance went, its text, who)
        self._sos: _Sos | None = None
        self._played: deque[tuple[float, str]] = deque(maxlen=8)
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()  # alert deliveries still running in the background
        self._last_location_push = -math.inf
        self._counter = 0
        self._outbox: asyncio.Queue[dict] = asyncio.Queue(maxsize=500)

    # --- plumbing -------------------------------------------------------------
    def _id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def _log(self, kind: str, detail: str) -> None:
        self.alert_log.append(AlertSummary(ts=self.clock(), kind=kind, detail=detail))

    def _rider_lang(self) -> str:
        return self.cfg.language if self.cfg.language in (HI, EN) else HI

    def _err(self, exc: SpeechError) -> dict:
        return _ev(ErrorEvent(code=exc.code, message=exc.message or exc.code))

    def _remember(self, text: str) -> None:
        self._played.append((self.clock(), normalize(text)))

    def _is_echo(self, text: str, now: float) -> bool:
        norm = normalize(text)
        # A phone or laptop speaker next to its own microphone hears Hera's voice again, and the speech-to-text
        # garbles it (a lot, in Kannada). A long enough sentence only has to be roughly like what was just played.
        loose = config.ECHO_NOISY_MIN if len(norm) >= config.ECHO_NOISY_MIN_CHARS else config.ECHO_MATCH_MIN
        return any(
            now - at <= config.ECHO_WINDOW_SECONDS and fuzz.ratio(norm, played) >= min(loose, config.ECHO_MATCH_MIN)
            for at, played in self._played
        )

    def publish(self, events: list[dict]) -> None:
        """Queue events for whoever is connected. If nobody is, they wait (oldest dropped when full)."""
        for event in events:
            if self._outbox.full():
                self._outbox.get_nowait()
            self._outbox.put_nowait(event)

    async def next_event(self) -> dict:
        return await self._outbox.get()

    async def _deliver(self, what: str, work: Awaitable[None]) -> None:
        """Send an alert without ever letting it hold up or break the alarm.

        The ride waits at most ALERT_INLINE_SECONDS for the delivery. If the channel is slow, the delivery
        carries on in the background and the alarm moves on. If it fails, the failure is logged, never raised.
        """
        task = asyncio.ensure_future(self._attempt(what, work))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=config.ALERT_INLINE_SECONDS)
        except asyncio.TimeoutError:
            pass  # still being delivered in the background

    async def _attempt(self, what: str, work: Awaitable[None]) -> None:
        try:
            await work
        except AlertDeliveryError as exc:
            self._log("sos_error", f"{what} failed: {exc}")
        except Exception as exc:  # whatever goes wrong, the alarm carries on
            self._log("sos_error", f"{what} failed: {type(exc).__name__}")

    async def drain(self) -> None:
        """Wait for background deliveries to finish (used at shutdown and in tests)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    def expired(self, now: float) -> bool:
        return (
            self.state is RideState.ENDED
            and self.ended_at is not None
            and now - self.ended_at > config.RIDE_KEEP_SECONDS
            and not self._sos_counting()
        )

    # --- speaking -------------------------------------------------------------
    async def _say(
        self, text: str, lang: str, *, label: str = HERA_LABEL, target: str = "speaker", cacheable: bool = False
    ) -> list[dict]:
        try:
            audio = await self.speech.speak(text, lang, cacheable=cacheable)
        except SpeechError as exc:
            return [self._err(exc)]
        self._remember(text)
        return [
            _ev(
                PlayAudioEvent(
                    id=self._id("a"), audio_b64=_b64(audio.data), codec=audio.codec,
                    voice="neutral", label=label, target=target,
                )
            )
        ]

    async def _say_system(self, key: str, lang: str) -> list[dict]:
        try:
            audio = await self.speech.speak_system_line(key, lang)
        except SpeechError as exc:
            return [self._err(exc)]
        self._remember(SYSTEM_LINES[key][lang])
        return [
            _ev(
                PlayAudioEvent(
                    id=self._id("a"), audio_b64=_b64(audio.data), codec=audio.codec,
                    voice="neutral", label=HERA_LABEL, target="speaker",
                )
            )
        ]

    async def _ask(self, qid: str, text: str, lang: str, *, cacheable: bool = False) -> list[dict]:
        """A question for her. If speech is down, the text still goes out (no audio)."""
        audio: Audio | None = None
        try:
            audio = await self.speech.speak(text, lang, cacheable=cacheable)
            self._remember(text)
        except SpeechError:
            audio = None
        return [
            _ev(
                AskUserEvent(
                    id=qid, prompt_text=text,
                    audio_b64=_b64(audio.data) if audio else None, codec=audio.codec if audio else None,
                )
            )
        ]

    # --- starting and ending ------------------------------------------------------
    async def start(self) -> list[dict]:
        async with self._lock:
            return await self._start()

    async def _start(self) -> list[dict]:
        if self.state is not RideState.IDLE:
            return []
        self.state = RideState.RIDING
        self.started_at = self.clock()
        events = [_ev(SosStateEvent(state="armed"))]  # the app logs this; it is never shown on the Ride screen
        events += await self._say_system("boarding", KN)  # the neutral Kannada announcement to the driver
        return events

    async def end_ride(self) -> list[dict]:
        async with self._lock:
            return await self._end_ride()

    async def _end_ride(self) -> list[dict]:
        if self.state is RideState.ENDED:
            return []
        self.state = RideState.ENDED
        self.ended_at = self.clock()
        self._pending.clear()
        amount = self.fare.agreed
        if amount is not None:
            her = render("ride_ended", self._rider_lang(), amount=amount)
            his = render("ride_ended", KN, amount=amount)
        else:
            her = render("ride_ended_plain", self._rider_lang())
            his = render("ride_ended_plain", KN)
        events = await self._say(her, self._rider_lang(), cacheable=True)
        events += await self._say(his, KN, cacheable=True)
        return events

    def summary(self) -> RideEndResponse:
        end = self.ended_at if self.ended_at is not None else self.clock()
        start = self.started_at if self.started_at is not None else end
        return RideEndResponse(fare_locked=self.fare.agreed, duration_s=int(end - start), alerts=list(self.alert_log))

    # --- the silent alarm ---------------------------------------------------------
    def _sos_counting(self) -> bool:
        return self._sos is not None and self._sos.phase == "countdown"

    async def _trigger_sos(self, reason: str) -> list[dict]:
        if self._sos_counting():
            return []
        now = self.clock()
        info = SosInfo(
            ride_id=self.cfg.ride_id, reason=reason, plate=self.cfg.plate, language=self.cfg.language,
            at=now, location=self.last_location, rider_name=self.cfg.rider_name, contacts=self.cfg.contacts,
        )
        self._sos = _Sos(info, now + config.SOS_CANCEL_WINDOW_SECONDS)
        self._log("sos", f"family alerted ({reason})")
        await self._deliver("family alert", self.alerts.family_alert(info))  # family first, straight away
        return [_ev(SosStateEvent(state="alerting")), _ev(SosStateEvent(state="countdown"))]

    async def _send_112(self, info: SosInfo) -> None:
        name_for = lambda lang: info.rider_name or UNNAMED_RIDER[lang]  # noqa: E731
        messages = {
            lang: render(
                "emergency_112", lang,
                name=name_for(lang), plate=spoken_plate(info.plate),
                location=spoken_location(info.location, lang), language=LANGUAGE_NAMES[lang][self._rider_lang()],
            )
            for lang in (KN, HI, EN)
        }

        async def voice_for(lang: str) -> bytes | None:
            try:
                return (await self.speech.speak(messages[lang], lang, cacheable=False)).data
            except SpeechError:
                return None  # no audio is fine: the text still goes out

        audio_list = await asyncio.gather(*(voice_for(lang) for lang in messages))
        await self.alerts.dispatch_112(info, messages, dict(zip(messages, audio_list)))
        self._log("simulated_112", "simulated 112 message sent (kn, hi, en)")

    async def _fire_112(self) -> list[dict]:
        assert self._sos is not None
        self._sos.phase = "fired"
        await self._deliver("simulated 112", self._send_112(self._sos.info))
        return [_ev(SosStateEvent(state="simulated_112"))]

    async def _cancel_sos(self) -> list[dict]:
        assert self._sos is not None
        self._sos.phase = "cancelled"
        await self._deliver("cancel notice", self.alerts.family_cancelled(self._sos.info))
        self._log("sos_cancelled", "cancelled by the rider's voice")
        self._watcher.snooze(self._route_ts if self._route_ts is not None else self.clock())
        return [_ev(SosStateEvent(state="cancelled"))]

    # --- timers -------------------------------------------------------------------
    async def tick(self, now: float | None = None) -> list[dict]:
        """Called every second by the server, connected or not: alarm countdown and question timeouts."""
        async with self._lock:
            now = self.clock() if now is None else now
            events: list[dict] = []
            if self._sos is not None and self._sos.phase == "countdown" and now >= self._sos.countdown_until:
                events += await self._fire_112()
            pending = self._pending.get("route_check")
            if pending is not None and pending.deadline is not None and now >= pending.deadline:
                events += await self._route_not_ok(pending)  # no answer in time counts as "not OK"
            return events

    # --- route watch ----------------------------------------------------------------
    async def handle_location(self, lat: float, lng: float, ts: float) -> list[dict]:
        async with self._lock:
            if self.state is not RideState.RIDING:
                return []
            self.last_location = (lat, lng)
            self._route_ts = ts
            await self._push_location(lat, lng)
            event = self._watcher.update((lat, lng), ts)
            if event is None:
                return []
            if event.kind == "arrived":
                self.arrived = True
                return []
            return await self._ask_route_check(event.kind)

    async def _push_location(self, lat: float, lng: float) -> None:
        """While an alarm is live, keep the family's map pin up to date (not more often than every 10 s)."""
        if self._sos is None or self._sos.phase not in ("countdown", "fired"):
            return
        now = self.clock()
        if now - self._last_location_push < config.ALERT_LOCATION_INTERVAL_SECONDS:
            return
        self._last_location_push = now
        await self._deliver("location update", self.alerts.location_update(self._sos.info, (lat, lng)))

    async def handle_simulate(self, kind: str) -> list[dict]:
        """The demo's "Simulate detour / long stop" buttons."""
        async with self._lock:
            if self.state is not RideState.RIDING or kind not in ("detour", "long_stop"):
                return []
            self._watcher.simulate(kind, self.clock())  # type: ignore[arg-type]
            return await self._ask_route_check(kind)  # type: ignore[arg-type]

    async def _ask_route_check(self, kind: Literal["detour", "long_stop"]) -> list[dict]:
        if "route_check" in self._pending or self._sos_counting() or self.arrived:
            return []
        qid = self._id("q")
        self._pending["route_check"] = _Pending(
            qid, "route_check", deadline=self.clock() + config.ASK_TIMEOUT_SECONDS, route_kind=kind
        )
        self._log("route_alert", kind)
        rider_key, driver_key = ("long_stop_rider", "long_stop_driver") if kind == "long_stop" else ("route_check_rider", "route_check_driver")
        events = [_ev(RouteAlertEvent(kind=kind, state="asking"))]
        events += await self._ask(qid, SYSTEM_LINES[rider_key][self._rider_lang()], self._rider_lang(), cacheable=True)
        events += await self._say_system(driver_key, KN)
        return events

    async def _route_ok(self, pending: _Pending) -> list[dict]:
        self._pending.pop("route_check", None)
        self._watcher.snooze(self._route_ts if self._route_ts is not None else self.clock())
        self._log("route_ok", f"she said she is OK ({pending.route_kind})")
        return [_ev(RouteAlertEvent(kind=pending.route_kind, state="ok"))]  # type: ignore[arg-type]

    async def _route_not_ok(self, pending: _Pending) -> list[dict]:
        self._pending.pop("route_check", None)
        events = [_ev(RouteAlertEvent(kind=pending.route_kind, state="escalating"))]  # type: ignore[arg-type]
        events += await self._trigger_sos(f"route:{pending.route_kind}")
        return events

    # --- fare ------------------------------------------------------------------------
    async def _find_trip(self, text: str, lang: str) -> tuple[Literal["found", "missed", "demo"], Trip | None]:
        """Where she said she is going, on the map. "demo" = use the demo route (no lookup, or it could not be done)."""
        origin = self.last_location or self.cfg.origin
        if self.places is None or origin is None:
            return "demo", None
        # Her words two ways: translated to English, and written in English letters ("Forum mall jaana hai"). A short
        # fragment is sometimes mistranslated ("Forum Mall" came back as "Forum Mall is open"), and the second way
        # does not depend on that.
        tasks = [self.speech.translate(text, lang, EN)]
        if lang != EN:
            tasks.append(self.speech.transliterate(text, lang, EN))
        wordings: list[str] = []
        for got in await asyncio.gather(*tasks, return_exceptions=True):
            said = got.text if isinstance(got, Translation) else got
            if isinstance(said, str) and said.strip():
                wordings.append(said)
        if not wordings:
            log.info("map lookup not possible (no English words): demo route used")
            return "demo", None
        try:
            trip = await asyncio.wait_for(self.places.trip(wordings, origin), config.PLACES_TOTAL_SECONDS)
        except (PlacesUnavailable, asyncio.TimeoutError) as exc:
            log.info("map lookup not possible (%s): demo route used", type(exc).__name__)
            return "demo", None
        if trip is not None:
            return "found", trip
        self._dest_misses += 1
        log.info("place not found (miss %d)", self._dest_misses)
        return ("missed", None) if self._dest_misses < config.PLACES_MAX_MISSES else ("demo", None)

    async def _translate_for_driver(self, text: str, lang: str, trip: Trip) -> Translation:
        """The driver's sentence for a destination found on the map: a whole sentence around the place's name."""
        try:
            made = await self.speech.translate(f"I need to go to {trip.destination}.", EN, KN)
        except SpeechError:
            return await self.speech.translate(text, lang, KN)  # the plain translation of what she said
        return Translation(text, lang, KN, made.text, "machine")

    async def _quote_fare(self, trip: Trip | None = None) -> list[dict]:
        """`trip` is where she is going (None = the demo route)."""
        if trip is not None:
            self.trip = trip
            if trip.route:
                try:
                    self._watcher.set_route(Polyline(trip.route))
                except ValueError:
                    pass  # an unusable line: no detour watch, the fare still follows the distance
            meter = meter_fare(trip.distance_km)
            line = render("fare_quote_place", self._rider_lang(), place=trip.destination, km=f"{trip.distance_km:g}", meter=meter)
        else:
            meter = route_fare(self.route)
            line = render("fare_quote", self._rider_lang(), meter=meter)
        log.info("fare quoted from %s", "the map distance" if trip else "the demo route")
        self.fare = FareState("quoted", meter)
        qid = self._id("q")
        self._pending["fare_confirm"] = _Pending(qid, "fare_confirm")
        events = [self._fare_event("quoted", meter, None)]
        events += await self._ask(qid, line, self._rider_lang(), cacheable=trip is None)
        events += await self._say(render("fare_quote", KN, meter=meter), KN, cacheable=True)
        return events

    def _fare_event(self, state: str, meter: int, quoted: int | None) -> dict:
        """Every fare event names the place when it came from the map, so the app never has to remember or guess it."""
        trip = self.trip
        return _ev(FareEvent(
            state=state, meter=meter, quoted=quoted,  # type: ignore[arg-type]
            destination=trip.destination if trip else None, distance_km=trip.distance_km if trip else None,
        ))

    def _lock_fare(self, amount: int, quoted: int | None) -> list[dict]:
        self.fare = FareState("locked", self.fare.meter, quoted, amount)
        self._pending.pop("fare_confirm", None)
        self._pending.pop("fare_dispute", None)
        self._log("fare_locked", f"fare locked at {amount}")
        # The app shows the locked amount as `quoted` if present, otherwise `meter`.
        return [self._fare_event("locked", self.fare.meter or amount, quoted)]

    async def _on_quote(self, amount: int) -> list[dict]:
        meter = self.fare.meter
        assert meter is not None
        decision = decide_fare(meter, amount)
        if decision.state == "locked":
            return self._lock_fare(decision.agreed or meter, amount)
        self.fare = FareState("disputed", meter, amount)
        self._pending.pop("fare_confirm", None)
        self._pending["fare_dispute"] = _Pending(self._id("q"), "fare_dispute", quoted=amount)
        events = [self._fare_event("disputed", meter, amount)]
        events += await self._ask(
            self._pending["fare_dispute"].id,
            render("fare_dispute_rider", self._rider_lang(), meter=meter, quoted=amount),
            self._rider_lang(),
        )
        events += await self._say(render("fare_dispute_driver", KN, meter=meter), KN, cacheable=True)
        return events

    # --- one utterance -------------------------------------------------------------
    async def handle_utterance(self, event: UtteranceEvent) -> list[dict]:
        async with self._lock:
            self._trace = None
            events = await self._utterance(event)
            self._log_trace()
            return events

    def _mark(self, route: str, text: str, voice: VoiceResult | None) -> None:
        self._trace = (route, text, voice)

    def _log_trace(self) -> None:
        """One line per utterance: where it went and the numbers behind that. Never the words themselves."""
        if self._trace is None:
            return
        route, text, voice = self._trace
        sim = "-" if voice is None or voice.similarity is None else f"{voice.similarity:.2f}"
        scores = ""
        if text:
            safe = f"{phrase_score(text, self.cfg.safe_text):.0f}/{sound_score(text, self.cfg.safe_text):.0f}"
            end = f"{phrase_score(text, self.cfg.end_text):.0f}/{sound_score(text, self.cfg.end_text):.0f}" if self.cfg.end_text else "-"
            scores = f" safe(words/sound)={safe} end={end} words={len(text.split())}"
        log.info("heard: route=%s speaker=%s similarity=%s sos=%s%s", route, voice.speaker if voice else "-", sim, self._sos.phase if self._sos else "-", scores)

    async def _utterance(self, event: UtteranceEvent) -> list[dict]:
        if self.state is RideState.ENDED:
            return []
        try:
            wav = base64.b64decode(event.audio_b64, validate=True)
        except (binascii.Error, ValueError):
            return [_ev(ErrorEvent(code="bad_audio", message="audio_b64 is not valid base64"))]
        try:
            heard = await self.speech.transcribe(wav)
        except SpeechError as exc:
            return [self._err(exc)]
        text = heard.text.strip()
        if not text:
            return []
        now = self.clock()

        # 1. Hera's own voice coming back through the microphone
        if self._is_echo(text, now):
            self._mark("echo", "", None)
            return []

        voice = VoiceResult("you") if event.source == "hold" else await self.voice.judge(wav, heard)

        # 2. the silent alarm. Whatever happens, her safe phrase is never translated to the driver.
        hit = check_sos(text, self.cfg.safe_text)
        if hit:
            if self._sos_counting():
                # Her safe phrase again, in her verified voice, after the first few seconds: cancel. ("Hera help" never cancels.)
                waited = self.clock() - self._sos.info.at  # type: ignore[union-attr]
                if hit == "safe_phrase" and waited >= config.SOS_CANCEL_MIN_DELAY_SECONDS and self._is_her(voice, config.SAFE_SIMILARITY_MIN):
                    self._mark("cancel_by_safe_phrase", text, voice)
                    return await self._cancel_sos()
                self._mark("sos_ignored", text, voice)  # an alarm is already counting
                return []
            if voice.speaker != "driver" and self._similar_enough(voice, config.SAFE_SIMILARITY_MIN):
                self._mark("sos", text, voice)
                return await self._trigger_sos(hit)
            self._mark("sos_ignored", text, voice)  # said by the driver, or too unlike her voice
            return []

        # 3. "Hera cancel" (only in her voice, and only while the countdown runs)
        command = detect_command(text)
        if command is not None:
            if command == "cancel" and self._sos_counting() and self._is_her(voice, config.CANCEL_SIMILARITY_MIN):
                self._mark("cancel", text, voice)
                return await self._cancel_sos()
            # a command to Hera that does nothing now: never translate it to the driver
            self._mark(f"{command}_ignored" if command != "cancel" else ("cancel_no_alarm" if not self._sos_counting() else "cancel_voice_unsure"), text, voice)
            return []
        if addressed_to_hera(text):
            self._mark("addressed_to_hera", text, voice)
            return []  # e.g. "Hera, don't cancel": talking to Hera, not to the driver

        # 4. wake / end phrases
        if self.state is RideState.IDLE:
            if is_wake(text, self.cfg.wake_text) and self._is_her(voice, config.WAKE_SIMILARITY_MIN):
                self._mark("wake", text, voice)
                return await self._start()
            self._mark("idle_ignored", text, voice)
            return []
        if is_wake(text, self.cfg.wake_text) or self._is_end_ride(text):
            if self._is_end_ride(text) and self._is_her(voice, config.END_SIMILARITY_MIN) and not self._sos_counting():
                self._mark("end", text, voice)
                return await self._end_ride()
            self._mark("end_ignored" if self._is_end_ride(text) else "wake_ignored", text, voice)  # not her voice, or an alarm is counting
            return []

        # 4b. a question is waiting: is this the answer?
        answered = await self._answer_pending(text, voice)
        if answered is not None:
            self._mark("answer", text, voice)
            return answered

        # 4c. otherwise: translate and speak
        self._mark("translated", text, voice)
        return await self._translate_and_speak(text, heard, voice, event)

    @staticmethod
    def _similar_enough(voice: VoiceResult, minimum: float) -> bool:
        return voice.similarity is None or voice.similarity >= minimum

    def _is_her(self, voice: VoiceResult, minimum: float) -> bool:
        return voice.speaker == "you" and self._similar_enough(voice, minimum)

    def _is_end_ride(self, text: str) -> bool:
        if self.cfg.end_text and matches_phrase(text, self.cfg.end_text):
            return True  # her own end phrase
        if not any(phrase_score(text, trigger) >= config.PHRASE_MATCH_MIN for trigger in END_TRIGGERS):
            return False
        # "<wake phrase> ride khatam": the wake phrase only needs to be mostly there
        return phrase_score(text, self.cfg.wake_text) >= config.END_WAKE_MATCH_MIN

    async def _answer_pending(self, text: str, voice: VoiceResult) -> list[dict] | None:
        words = len(normalize(text).split())

        route = self._pending.get("route_check")
        if route is not None and voice.speaker == "you":
            if words <= MAX_ROUTE_ANSWER_WORDS:
                verdict = parse_yes_no(text, strict=True)
                if verdict == "yes":
                    return await self._route_ok(route)
                if verdict == "no":
                    return await self._route_not_ok(route)
            if (
                route.deadline is not None
                and route.extensions < config.ASK_EXTENSIONS
                and self._similar_enough(voice, config.SAFE_SIMILARITY_MIN)
            ):
                # She is talking (to the driver, say), just not answering: that is not "no answer". One more window.
                route.deadline += config.ASK_TIMEOUT_SECONDS
                route.extensions += 1
                log.info("route check: she is speaking, %d s more to answer", config.ASK_TIMEOUT_SECONDS)

        dispute = self._pending.get("fare_dispute")
        if dispute is not None and voice.speaker == "you" and words <= 5:
            key = match_fixed_phrase(text)
            if "meter" in normalize(text).split() or "मीटर" in normalize(text).split() or (key and key.key == "meter_on"):
                return self._lock_fare(self.fare.meter or 0, None) + await self._say(
                    render("fare_dispute_driver", KN, meter=self.fare.meter), KN, cacheable=True
                )
            verdict = parse_yes_no(text, strict=True)
            if verdict == "yes":
                return self._lock_fare(dispute.quoted or 0, dispute.quoted)
            if verdict == "no":
                return self._lock_fare(self.fare.meter or 0, None) + await self._say(
                    render("fare_dispute_driver", KN, meter=self.fare.meter), KN, cacheable=True
                )

        confirm = self._pending.get("fare_confirm")
        if confirm is not None and voice.speaker in ("you", "driver") and words <= MAX_FARE_ANSWER_WORDS:
            verdict = parse_yes_no(text, strict=True)
            if verdict == "yes":
                confirm.confirmed.add(voice.speaker)
                if {"you", "driver"} <= confirm.confirmed:
                    return self._lock_fare(self.fare.meter or 0, None)
                return []
            if verdict == "no":
                if voice.speaker == "you" and self.trip is not None:
                    # She said no to a quote for a place found on the map: most likely the place is wrong.
                    self._forget_destination()
                    return await self._say_system("destination_again", self._rider_lang())
                confirm.confirmed.clear()
                return []
        return None

    def _forget_destination(self) -> None:
        """Back to "no destination yet": she can say the place again and get a new fare. Only before the fare is locked."""
        self.fare = FareState()
        self.trip = None
        self._dest_misses = 0
        self._pending.pop("fare_confirm", None)
        self._watcher.clear_route()  # no road to be "off" until the right place is known

    async def _translate_and_speak(
        self, text: str, heard: Transcript, voice: VoiceResult, event: UtteranceEvent
    ) -> list[dict]:
        tid = self._id("t")
        if voice.speaker == "unknown":
            return [_ev(TranscriptEvent(id=tid, speaker="unknown", text=text, translation=None, lang=heard.language, ts=event.ts))]

        from_her = voice.speaker == "you"
        target = KN if from_her else self._rider_lang()
        # Her destination is found on the map FIRST. A bare place name ("Forum Mall") is too short for the translator
        # (it once came back as "Forum Mall is open"), so once the place is known the driver hears a whole sentence
        # built around its name instead.
        # A new place named after a quote for a place from the map (before the fare is locked) is a correction.
        correcting = self.fare.stage == "quoted" and self.trip is not None
        names_a_place = (
            from_her
            and (self.fare.stage == "none" or correcting)
            and could_be_destination(text)
            and match_fixed_phrase(text) is None
        )
        found: Trip | None = None
        if names_a_place and correcting:
            self._forget_destination()
        if names_a_place:
            outcome, found = await self._find_trip(text, heard.language)
            if outcome == "missed":  # nothing is said to the driver: she is asked to say the place again
                shown = TranscriptEvent(id=tid, speaker="you", text=text, translation=None, lang=heard.language, ts=event.ts)
                return [_ev(shown)] + await self._say_system("destination_unclear", self._rider_lang())
        try:
            translation = await self._translate_for_driver(text, heard.language, found) if found else await self.speech.translate(text, heard.language, target)
            # Only HER voice is ever cloned (with her consent). The driver is never cloned: his replies are spoken
            # in a natural human-sounding app voice and labelled.
            if from_her and self.cfg.voice_sample is not None:
                audio = await self.speech.speak_cloned(translation, self.cfg.voice_sample)  # neutral if slow or failing
            else:
                audio = await self.speech.speak_translation(translation)
        except SpeechError as exc:
            # still show what was heard; say what went wrong
            return [
                _ev(TranscriptEvent(id=tid, speaker=voice.speaker, text=text, translation=None, lang=heard.language, ts=event.ts)),
                self._err(exc),
            ]
        self._remember(translation.text)
        events = [
            _ev(TranscriptEvent(id=tid, speaker=voice.speaker, text=text, translation=translation.text, lang=heard.language, ts=event.ts)),
            _ev(
                PlayAudioEvent(
                    id=tid, audio_b64=_b64(audio.data), codec=audio.codec, voice=audio.voice,
                    label=TRANSLATED_LABEL, target="speaker" if from_her else "earphone",
                )
            ),
        ]
        if not from_her and self.fare.stage in ("quoted", "disputed"):
            amount = parse_amount(text)
            if amount is not None:
                events += await self._on_quote(amount)
        elif names_a_place and translation.kind != "fixed":
            events += await self._quote_fare(found)  # the first thing she says that names a place
        return events

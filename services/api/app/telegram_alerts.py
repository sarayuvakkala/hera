"""Telegram alerts: the family alert with a live location, the cancel notice, and the SIMULATED 112 message.

What it can do is deliberately small. Only five Telegram methods are allowed (see ALLOWED_METHODS) and
every request goes to api.telegram.org, so this code cannot place a call of any kind: 112 is only ever a
message and voice notes in a demo "dispatcher" chat, clearly labelled as a simulation.

Failure handling: a slow, failing or unreachable Telegram raises AlertDeliveryError (or is swallowed when
only some chats failed). The ride logs it and carries on; it never stops the alarm. The bot token is in
every request URL, so it is stripped from every error and is never part of an error message or a repr.

Turned on only when ALERTS_MODE=telegram, a bot token is set, and at least one chat is configured.
Otherwise the app uses the in-memory mock (see build_alert_sink).
"""

from __future__ import annotations

import asyncio
import math
import time
from typing import Awaitable, Callable, Literal

import httpx

from . import config
from .alerts import AlertDeliveryError, AlertSink, MockAlerts, SosInfo, family_message
from .config import Settings

ALLOWED_METHODS = frozenset(
    {"sendMessage", "sendLocation", "editMessageLiveLocation", "stopMessageLiveLocation", "sendVoice"}
)
LANGUAGE_ORDER = ("kn-IN", "hi-IN", "en-IN")
SIMULATION_HEADER = (
    "🚨 SIMULATED 112 DISPATCH. This is a demo: no real emergency call was made and no real emergency "
    "service was contacted.\nRide {ride_id}, auto {plate}."
)


class TelegramError(Exception):
    """A Telegram call failed. The message never contains the bot token."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message


class TelegramClient:
    def __init__(
        self,
        token: str,
        *,
        base_url: str = "https://api.telegram.org",
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = config.TELEGRAM_TIMEOUT_SECONDS,
        retries: int = 1,
        backoff: float = 0.5,
    ) -> None:
        self._token = token
        self._base_url = base_url
        self._transport = transport
        self._timeout = timeout
        self._retries = retries
        self._backoff = backoff
        self._http_client: httpx.AsyncClient | None = None

    def __repr__(self) -> str:
        return "TelegramClient(token=***)"

    def _http(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                base_url=self._base_url, timeout=self._timeout, transport=self._transport
            )
        return self._http_client

    async def aclose(self) -> None:
        if self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None

    def _clean(self, text: object) -> str:
        return str(text).replace(self._token, "***")[:200]

    async def call(self, method: str, *, json: dict | None = None, data: dict | None = None, files: dict | None = None) -> dict:
        if method not in ALLOWED_METHODS:
            raise ValueError(f"Telegram method not allowed: {method}")
        path = f"/bot{self._token}/{method}"
        response: httpx.Response | None = None
        for attempt in range(self._retries + 1):
            last = attempt == self._retries
            try:
                response = await self._http().post(path, json=json, data=data, files=files)
            except httpx.TimeoutException:
                if last:
                    raise TelegramError("timeout", method) from None  # `from None`: the URL (token) is not chained
                await asyncio.sleep(self._backoff)
                continue
            except httpx.HTTPError as exc:
                raise TelegramError("network", type(exc).__name__) from None
            if response.status_code in (429, 500, 502, 503, 504) and not last:
                await asyncio.sleep(min(self._retry_after(response), 2.0))
                continue
            break

        assert response is not None
        try:
            body = response.json()
        except ValueError:
            raise TelegramError("bad_response", f"HTTP {response.status_code}") from None
        if isinstance(body, dict) and body.get("ok") is True:
            result = body.get("result")
            return result if isinstance(result, dict) else {}
        description = body.get("description", "error") if isinstance(body, dict) else "error"
        code = body.get("error_code", response.status_code) if isinstance(body, dict) else response.status_code
        raise TelegramError(str(code), self._clean(description))

    def _retry_after(self, response: httpx.Response) -> float:
        try:
            return float(response.json().get("parameters", {}).get("retry_after", self._backoff))
        except (ValueError, AttributeError, TypeError):
            return self._backoff

    async def send_message(self, chat_id: str, text: str) -> int:
        result = await self.call(
            "sendMessage", json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
        )
        return int(result.get("message_id", 0))

    async def send_location(self, chat_id: str, lat: float, lng: float, live_period: int) -> int:
        result = await self.call(
            "sendLocation", json={"chat_id": chat_id, "latitude": lat, "longitude": lng, "live_period": live_period}
        )
        return int(result.get("message_id", 0))

    async def edit_live_location(self, chat_id: str, message_id: int, lat: float, lng: float) -> None:
        try:
            await self.call(
                "editMessageLiveLocation",
                json={"chat_id": chat_id, "message_id": message_id, "latitude": lat, "longitude": lng},
            )
        except TelegramError as exc:
            if "not modified" not in exc.message.lower():  # the auto has not moved: nothing to update
                raise

    async def stop_live_location(self, chat_id: str, message_id: int) -> None:
        await self.call("stopMessageLiveLocation", json={"chat_id": chat_id, "message_id": message_id})

    async def send_voice(self, chat_id: str, audio: bytes, caption: str, filename: str) -> int:
        result = await self.call(
            "sendVoice",
            data={"chat_id": chat_id, "caption": caption[:1000]},
            files={"voice": (filename, audio, "audio/mpeg")},
        )
        return int(result.get("message_id", 0))


class TelegramAlerts:
    """The AlertSink that talks to Telegram."""

    def __init__(
        self,
        client: TelegramClient,
        *,
        family_chat_ids: tuple[str, ...],
        dispatch_chat_id: str | None,
        clock: Callable[[], float] = time.time,
        location_min_interval: float = 5.0,
    ) -> None:
        self._client = client
        self._family = tuple(c for c in family_chat_ids if c)
        self._dispatch = dispatch_chat_id or None
        self._clock = clock
        self._min_interval = location_min_interval
        self._live: dict[tuple[str, str], int] = {}  # (ride_id, chat_id) -> the live-location message
        self._last_push: dict[str, float] = {}
        self.last_ok: bool | None = None  # None until the first delivery; False if the last one failed everywhere
        self.last_error: str | None = None

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _fan_out(self, chats: tuple[str, ...], send: Callable[[str], Awaitable[None]], what: str) -> None:
        """Send to every chat at once. Fine if some fail; an error only if all of them do."""
        results = await asyncio.gather(*(send(chat) for chat in chats), return_exceptions=True)
        failures = [r for r in results if isinstance(r, Exception)]
        if chats and len(failures) == len(chats):
            self.last_ok = False
            self.last_error = str(failures[0])[:200]
            raise AlertDeliveryError(f"{what}: all {len(chats)} sends failed ({self.last_error})")
        self.last_ok = True
        self.last_error = None

    async def _start_live(self, info: SosInfo, chat: str, location: tuple[float, float]) -> None:
        message_id = await self._client.send_location(
            chat, location[0], location[1], config.TELEGRAM_LIVE_PERIOD_SECONDS
        )
        self._live[(info.ride_id, chat)] = message_id

    async def family_alert(self, info: SosInfo) -> None:
        if not self._family:
            raise AlertDeliveryError("no family chat is configured")
        text = family_message(info)

        async def one(chat: str) -> None:
            await self._client.send_message(chat, text)
            if info.location is not None:
                try:
                    await self._start_live(info, chat, info.location)
                except TelegramError:
                    pass  # the text already has the map link, so a failed pin is not a failed alert

        await self._fan_out(self._family, one, "family alert")

    async def location_update(self, info: SosInfo, location: tuple[float, float]) -> None:
        if not self._family:
            return
        now = self._clock()
        if now - self._last_push.get(info.ride_id, -math.inf) < self._min_interval:
            return
        self._last_push[info.ride_id] = now

        async def one(chat: str) -> None:
            message_id = self._live.get((info.ride_id, chat))
            if message_id is None:
                await self._start_live(info, chat, location)  # no pin yet (the location was unknown at first)
            else:
                await self._client.edit_live_location(chat, message_id, location[0], location[1])

        await self._fan_out(self._family, one, "location update")

    async def family_cancelled(self, info: SosInfo) -> None:
        if not self._family:
            return
        text = f"Hera: the earlier alert for auto {info.plate} was cancelled by the rider."

        async def one(chat: str) -> None:
            await self._client.send_message(chat, text)
            message_id = self._live.pop((info.ride_id, chat), None)
            if message_id is not None:
                try:
                    await self._client.stop_live_location(chat, message_id)
                except TelegramError:
                    pass

        await self._fan_out(self._family, one, "cancel notice")
        self._last_push.pop(info.ride_id, None)

    async def dispatch_112(
        self, info: SosInfo, messages: dict[str, str], audio: dict[str, bytes | None]
    ) -> None:
        """The SIMULATED 112 message: a labelled text, then one voice note per language, in the demo chat."""
        chat = self._dispatch
        if chat is None:
            raise AlertDeliveryError("no dispatcher chat is configured for the simulated 112 message")
        try:
            await self._client.send_message(chat, SIMULATION_HEADER.format(ride_id=info.ride_id, plate=info.plate))
        except TelegramError as exc:
            self.last_ok, self.last_error = False, str(exc)[:200]
            raise AlertDeliveryError(f"simulated 112 header failed ({self.last_error})") from None

        failures: list[Exception] = []
        languages = [lang for lang in LANGUAGE_ORDER if lang in messages]
        for lang in languages:  # one after another, so they arrive in order
            text = messages[lang]
            try:
                data = audio.get(lang)
                if data:
                    await self._client.send_voice(chat, data, f"[{lang}] {text}", f"112_{lang}.mp3")
                else:
                    await self._client.send_message(chat, f"[{lang}] {text}")
            except TelegramError as exc:
                failures.append(exc)
        if languages and len(failures) == len(languages):
            self.last_ok, self.last_error = False, str(failures[0])[:200]
            raise AlertDeliveryError(f"simulated 112: all {len(languages)} messages failed ({self.last_error})")
        self.last_ok, self.last_error = True, None


def chats_seen(updates: list[dict]) -> dict[str, str]:
    """From Telegram's getUpdates: every chat that has messaged the bot -> "name (type)".

    Family members and the demo dispatcher chat must send /start to the bot first; this is how you find
    the chat ids to put in TELEGRAM_FAMILY_CHAT_IDS and TELEGRAM_DISPATCH_CHAT_ID.
    """
    found: dict[str, str] = {}
    for update in updates:
        if not isinstance(update, dict):
            continue
        for key in ("message", "edited_message", "channel_post", "my_chat_member"):
            chat = (update.get(key) or {}).get("chat") if isinstance(update.get(key), dict) else None
            if not isinstance(chat, dict) or "id" not in chat:
                continue
            name = chat.get("title") or " ".join(
                part for part in (chat.get("first_name"), chat.get("last_name")) if part
            ) or chat.get("username") or "unnamed"
            found[str(chat["id"])] = f"{name} ({chat.get('type', 'chat')})"
    return found


def telegram_ready(settings: Settings) -> bool:
    """A bot token and at least one chat to send to."""
    return bool(
        settings.telegram_bot_token and (settings.telegram_family_chat_ids or settings.telegram_dispatch_chat_id)
    )


def effective_alerts_mode(settings: Settings) -> Literal["mock", "telegram"]:
    """What the app will really do: Telegram only if asked for AND ready, otherwise the mock."""
    return "telegram" if settings.alerts_mode == "telegram" and telegram_ready(settings) else "mock"


def build_alert_sink(settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None) -> AlertSink:
    if effective_alerts_mode(settings) == "telegram":
        return TelegramAlerts(
            TelegramClient(settings.telegram_bot_token, transport=transport),
            family_chat_ids=settings.telegram_family_chat_ids,
            dispatch_chat_id=settings.telegram_dispatch_chat_id or None,
        )
    return MockAlerts()

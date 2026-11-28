"""Offline tests for the Telegram alerts. Telegram is a fake server (httpx.MockTransport) that records
every request, so nothing here touches the network, a real bot, or a real phone."""

import asyncio
import json
import re
import time

import httpx
import pytest

from app import config
from app.alerts import AlertDeliveryError, MockAlerts, SosInfo
from app.config import load_settings
from app.telegram_alerts import (
    ALLOWED_METHODS,
    TelegramAlerts,
    TelegramClient,
    TelegramError,
    build_alert_sink,
    chats_seen,
    effective_alerts_mode,
)
from tests.test_ride import Clock, FakeSpeech, Harness, PLATE, SAFE, sos_states, trigger_sos, utterance_for

TOKEN = "123456:ABC-this-is-a-secret-token"
FAMILY = ("111", "222")
DISPATCH = "-999"
KN, HI, EN = "kn-IN", "hi-IN", "en-IN"


# --- a fake Telegram ---------------------------------------------------------------------
class FakeTelegram:
    def __init__(self):
        self.requests: list[dict] = []
        self.queue: dict[str, list] = {}  # method -> responses (or exceptions) to hand out first
        self.fail_chats: set[str] = set()
        self.delay = 0.0
        self.down = False
        self._next_id = 100

    async def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:  # a network error whose own message contains the URL, and so the token
            raise httpx.ConnectError(f"All connection attempts failed: {request.url}")
        if self.delay:
            await asyncio.sleep(self.delay)
        method = request.url.path.rsplit("/", 1)[-1]
        payload: dict = {}
        if request.headers.get("content-type", "").startswith("application/json"):
            payload = json.loads(request.content)
            chat = str(payload.get("chat_id"))
        else:
            found = re.search(rb'name="chat_id"\r\n\r\n([^\r]+)', request.content)
            chat = found.group(1).decode() if found else ""
        self.requests.append(
            {"method": method, "chat": chat, "json": payload, "body": request.content,
             "host": request.url.host, "path": request.url.path}
        )
        if self.queue.get(method):
            item = self.queue[method].pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        if chat in self.fail_chats:
            return httpx.Response(400, json={"ok": False, "error_code": 400, "description": "Bad Request: chat not found"})
        self._next_id += 1
        return httpx.Response(200, json={"ok": True, "result": {"message_id": self._next_id}})

    def sent(self, method=None, chat=None):
        return [r for r in self.requests if (method is None or r["method"] == method) and (chat is None or r["chat"] == chat)]


def make_sink(fake, *, family=FAMILY, dispatch=DISPATCH, clock=None, **kwargs):
    client = TelegramClient(TOKEN, transport=httpx.MockTransport(fake.handler), backoff=0)
    extra = {"clock": clock} if clock else {}
    return TelegramAlerts(client, family_chat_ids=family, dispatch_chat_id=dispatch, **extra, **kwargs)


def info(location=(12.953, 77.64), ride_id="r_1"):
    return SosInfo(ride_id, "safe_phrase", PLATE, HI, 1000.0, location=location)


MESSAGES = {KN: "ಕನ್ನಡ ಸಂದೇಶ", HI: "हिंदी संदेश", EN: "English message"}
AUDIO = {KN: b"kn-audio", HI: b"hi-audio", EN: b"en-audio"}


# --- family alert and live location ------------------------------------------------------------
async def test_the_family_alert_sends_the_text_and_a_live_location_to_every_family_chat():
    fake = FakeTelegram()
    await make_sink(fake).family_alert(info())
    for chat in FAMILY:
        (text,) = fake.sent("sendMessage", chat)
        assert PLATE in text["json"]["text"] and "maps.google.com/?q=12.95300,77.64000" in text["json"]["text"]
        (pin,) = fake.sent("sendLocation", chat)
        assert (pin["json"]["latitude"], pin["json"]["longitude"]) == (12.953, 77.64)
        assert pin["json"]["live_period"] == config.TELEGRAM_LIVE_PERIOD_SECONDS
    assert fake.sent(chat=DISPATCH) == []  # the dispatcher chat only ever gets the simulated 112 message


async def test_without_a_known_location_only_the_text_goes_out_then_the_pin_follows():
    fake = FakeTelegram()
    clock = Clock(0.0)
    sink = make_sink(fake, clock=clock)
    await sink.family_alert(info(location=None))
    assert fake.sent("sendLocation") == []
    await sink.location_update(info(location=None), (12.9, 77.6))
    assert len(fake.sent("sendLocation")) == 2  # one live pin per family chat
    clock.advance(10)
    await sink.location_update(info(location=None), (12.91, 77.61))
    edits = fake.sent("editMessageLiveLocation")
    assert len(edits) == 2 and edits[0]["json"]["latitude"] == 12.91


async def test_location_updates_are_not_sent_more_often_than_the_minimum_interval():
    fake = FakeTelegram()
    clock = Clock(0.0)
    sink = make_sink(fake, clock=clock, location_min_interval=5.0)
    await sink.family_alert(info())
    await sink.location_update(info(), (12.9, 77.6))
    first = len(fake.requests)
    clock.advance(2)
    await sink.location_update(info(), (12.91, 77.61))
    assert len(fake.requests) == first  # too soon: nothing sent
    clock.advance(4)
    await sink.location_update(info(), (12.92, 77.62))
    assert len(fake.requests) > first


async def test_an_unchanged_location_is_not_an_error():
    fake = FakeTelegram()
    sink = make_sink(fake, clock=Clock(0.0))
    await sink.family_alert(info())
    fake.queue["editMessageLiveLocation"] = [
        httpx.Response(400, json={"ok": False, "error_code": 400, "description": "Bad Request: message is not modified"})
        for _ in FAMILY
    ]
    await sink.location_update(info(), (12.953, 77.64))  # does not raise


async def test_cancelling_tells_the_family_and_stops_the_live_location():
    fake = FakeTelegram()
    sink = make_sink(fake)
    await sink.family_alert(info())
    await sink.family_cancelled(info())
    texts = [r["json"]["text"] for r in fake.sent("sendMessage")]
    assert sum("cancelled by the rider" in t for t in texts) == len(FAMILY)
    assert len(fake.sent("stopMessageLiveLocation")) == len(FAMILY)


# --- the simulated 112 message ------------------------------------------------------------------
async def test_the_simulated_112_goes_to_the_dispatcher_chat_only_labelled_and_in_order():
    fake = FakeTelegram()
    await make_sink(fake).dispatch_112(info(), MESSAGES, AUDIO)
    assert [r["method"] for r in fake.requests] == ["sendMessage", "sendVoice", "sendVoice", "sendVoice"]
    assert {r["chat"] for r in fake.requests} == {DISPATCH}
    header = fake.requests[0]["json"]["text"]
    assert "SIMULATED 112" in header and "no real emergency call was made" in header
    for request, lang in zip(fake.requests[1:], (KN, HI, EN)):  # Kannada, Hindi, English
        assert AUDIO[lang] in request["body"]
        assert f"[{lang}] {MESSAGES[lang]}".encode() in request["body"]
        assert b"multipart/form-data" in request["body"][:300] or b'name="voice"' in request["body"]


async def test_a_language_without_audio_goes_out_as_text():
    fake = FakeTelegram()
    await make_sink(fake).dispatch_112(info(), MESSAGES, {KN: b"kn-audio", HI: None, EN: None})
    assert [r["method"] for r in fake.requests] == ["sendMessage", "sendVoice", "sendMessage", "sendMessage"]
    assert fake.requests[2]["json"]["text"] == f"[{HI}] {MESSAGES[HI]}"


async def test_no_dispatcher_chat_means_the_112_message_is_reported_not_sent_elsewhere():
    fake = FakeTelegram()
    with pytest.raises(AlertDeliveryError, match="dispatcher"):
        await make_sink(fake, dispatch=None).dispatch_112(info(), MESSAGES, AUDIO)
    assert fake.requests == []  # in particular, it is NOT sent to the family instead


async def test_no_family_chat_means_the_family_alert_is_reported():
    fake = FakeTelegram()
    with pytest.raises(AlertDeliveryError, match="family chat"):
        await make_sink(fake, family=()).family_alert(info())
    assert fake.requests == []


# --- it can never place a call ---------------------------------------------------------------------
async def test_only_five_message_methods_exist_and_everything_goes_to_telegram():
    assert ALLOWED_METHODS == {"sendMessage", "sendLocation", "editMessageLiveLocation", "stopMessageLiveLocation", "sendVoice"}
    fake = FakeTelegram()
    client = TelegramClient(TOKEN, transport=httpx.MockTransport(fake.handler))
    for forbidden in ("getUpdates", "forwardMessage", "answerCallbackQuery", "sendContact", "makeCall", "../sendMessage"):
        with pytest.raises(ValueError):
            await client.call(forbidden, json={})
    assert fake.requests == []

    sink = make_sink(fake, clock=Clock(0.0))  # a whole alarm: alert, update, cancel, 112
    await sink.family_alert(info())
    await sink.location_update(info(), (12.9, 77.6))
    await sink.family_cancelled(info())
    await sink.dispatch_112(info(), MESSAGES, AUDIO)
    assert {r["host"] for r in fake.requests} == {"api.telegram.org"}
    assert {r["method"] for r in fake.requests} <= ALLOWED_METHODS


# --- the bot token never leaks ---------------------------------------------------------------------------
async def test_the_token_is_not_in_the_repr_or_in_any_error():
    fake = FakeTelegram()
    client = TelegramClient(TOKEN, transport=httpx.MockTransport(fake.handler), backoff=0)
    assert TOKEN not in repr(client)

    fake.down = True  # the network error text itself contains the URL, and so the token
    with pytest.raises(TelegramError) as network:
        await client.send_message("111", "hi")
    assert TOKEN not in str(network.value) and "ConnectError" in str(network.value)
    assert network.value.__cause__ is None and network.value.__suppress_context__  # the URL is not chained either

    fake.down = False
    fake.queue["sendMessage"] = [
        httpx.Response(401, json={"ok": False, "error_code": 401, "description": f"Unauthorized: bad token {TOKEN}"})
    ]
    with pytest.raises(TelegramError) as unauthorised:
        await client.send_message("111", "hi")
    assert TOKEN not in str(unauthorised.value) and unauthorised.value.code == "401"


async def test_timeouts_server_errors_and_rate_limits_are_retried_once_then_reported():
    fake = FakeTelegram()
    client = TelegramClient(TOKEN, transport=httpx.MockTransport(fake.handler), backoff=0)

    fake.queue["sendMessage"] = [httpx.Response(502, text="bad gateway")]
    assert await client.send_message("111", "hi") > 0  # retried, then fine
    assert len(fake.sent("sendMessage")) == 2

    fake.requests.clear()
    fake.queue["sendMessage"] = [
        httpx.Response(429, json={"ok": False, "error_code": 429, "description": "Too Many Requests", "parameters": {"retry_after": 0}})
    ]
    assert await client.send_message("111", "hi") > 0
    assert len(fake.sent("sendMessage")) == 2

    fake.queue["sendMessage"] = [httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow")]
    with pytest.raises(TelegramError) as timeout:
        await client.send_message("111", "hi")
    assert timeout.value.code == "timeout"

    fake.queue["sendMessage"] = [httpx.Response(200, text="<html>not json</html>")]
    with pytest.raises(TelegramError) as bad:
        await client.send_message("111", "hi")
    assert bad.value.code == "bad_response"


# --- partial and total failure ---------------------------------------------------------------------------
async def test_one_family_chat_failing_does_not_fail_the_alert():
    fake = FakeTelegram()
    fake.fail_chats = {"222"}
    sink = make_sink(fake)
    await sink.family_alert(info())  # does not raise: chat 111 got it
    assert fake.sent("sendMessage", "111") and sink.last_ok is True


async def test_every_chat_failing_is_reported_and_recovers_on_the_next_success():
    fake = FakeTelegram()
    fake.fail_chats = {"111", "222"}
    sink = make_sink(fake)
    with pytest.raises(AlertDeliveryError) as failed:
        await sink.family_alert(info())
    assert TOKEN not in str(failed.value) and sink.last_ok is False and sink.last_error
    fake.fail_chats = set()
    await sink.family_alert(info())
    assert sink.last_ok is True and sink.last_error is None


async def test_a_failed_live_pin_does_not_fail_the_text_alert():
    fake = FakeTelegram()
    fake.queue["sendLocation"] = [httpx.Response(400, json={"ok": False, "error_code": 400, "description": "no live"})] * 2
    sink = make_sink(fake)
    await sink.family_alert(info())
    assert len(fake.sent("sendMessage")) == 2 and sink.last_ok is True


# --- the alarm never waits on Telegram ------------------------------------------------------------------
def alarm_harness(fake, monkeypatch, *, inline=0.05):
    monkeypatch.setattr(config, "ALERT_INLINE_SECONDS", inline)
    h = Harness()
    h.ride.alerts = make_sink(fake, clock=h.clock)
    return h


async def test_a_slow_telegram_does_not_slow_the_alarm(monkeypatch):
    fake = FakeTelegram()
    fake.delay = 0.4
    h = alarm_harness(fake, monkeypatch)
    await h.ride.start()
    began = time.perf_counter()
    events = await trigger_sos(h)
    assert time.perf_counter() - began < 0.3  # the alarm did not wait for the 0.4 s delivery
    assert sos_states(events) == ["alerting", "countdown"]
    await h.ride.drain()
    assert len(fake.sent("sendMessage")) == 2  # ...and the delivery still finished in the background


async def test_telegram_being_down_never_stops_the_alarm_or_the_112_message(monkeypatch):
    fake = FakeTelegram()
    fake.down = True
    h = alarm_harness(fake, monkeypatch)
    await h.ride.start()
    assert sos_states(await trigger_sos(h)) == ["alerting", "countdown"]
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]
    await h.ride.drain()
    failures = [a.detail for a in h.ride.alert_log if a.kind == "sos_error"]
    assert any(d.startswith("family alert failed") for d in failures)
    assert any(d.startswith("simulated 112 failed") for d in failures)
    assert all(TOKEN not in d for d in failures)


async def test_a_slow_112_delivery_does_not_hold_up_the_ride(monkeypatch):
    fake = FakeTelegram()
    h = alarm_harness(fake, monkeypatch)
    await h.ride.start()
    await trigger_sos(h)
    await h.ride.drain()
    fake.delay = 0.4
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS)
    began = time.perf_counter()
    assert sos_states(await h.ride.tick()) == ["simulated_112"]
    assert time.perf_counter() - began < 0.3
    await h.ride.drain()
    assert len(fake.sent("sendVoice", DISPATCH)) == 3


async def test_the_whole_alarm_through_the_ride_reaches_both_chats(monkeypatch):
    fake = FakeTelegram()
    h = alarm_harness(fake, monkeypatch, inline=1.0)
    await h.ride.start()
    await trigger_sos(h)
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS)
    await h.ride.tick()
    await h.ride.drain()
    assert len(fake.sent("sendMessage", "111")) == 1 and len(fake.sent("sendMessage", "222")) == 1
    voices = fake.sent("sendVoice", DISPATCH)
    assert len(voices) == 3 and all(b"audio|" in v["body"] for v in voices)
    assert any(b"audio|kn-IN|" in v["body"] for v in voices)  # the speech layer's audio, not a placeholder
    assert "simulated_112" in [a.kind for a in h.ride.alert_log]


# --- live location from the ride --------------------------------------------------------------------------
async def test_the_family_pin_follows_the_auto_during_an_alarm_but_not_before_or_after(monkeypatch):
    fake = FakeTelegram()
    h = alarm_harness(fake, monkeypatch, inline=1.0)
    await h.ride.start()
    await h.ride.handle_location(12.94, 77.63, 1.0)
    assert fake.requests == []  # no alarm: nothing is shared

    await trigger_sos(h)
    pins = len(fake.sent("sendLocation"))
    assert pins == 2  # the pin went out with the alert
    h.clock.advance(11)
    await h.ride.handle_location(12.95, 77.64, 2.0)
    assert len(fake.sent("editMessageLiveLocation")) == 2
    h.clock.advance(3)
    await h.ride.handle_location(12.96, 77.65, 3.0)
    assert len(fake.sent("editMessageLiveLocation")) == 2  # too soon: the ride throttles to every 10 s

    await h.say("Hera cancel")  # her voice, language-routed
    await h.ride.drain()
    stops = len(fake.sent("stopMessageLiveLocation"))
    assert stops == 2
    before = len(fake.requests)
    h.clock.advance(60)
    await h.ride.handle_location(12.97, 77.66, 4.0)
    assert len(fake.requests) == before  # cancelled: no more location is shared


# --- choosing the sink, and the honest health check ---------------------------------------------------------
@pytest.fixture
def env(monkeypatch):
    for name in ("ALERTS_MODE", "TELEGRAM_BOT_TOKEN", "TELEGRAM_FAMILY_CHAT_IDS", "TELEGRAM_DISPATCH_CHAT_ID",
                 "SARVAM_API_KEY", "WISPR_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    def set_env(**values):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        return load_settings()

    return set_env


@pytest.mark.parametrize(
    "values, mode",
    [
        ({"ALERTS_MODE": "mock", "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_FAMILY_CHAT_IDS": "111"}, "mock"),
        ({"ALERTS_MODE": "telegram", "TELEGRAM_FAMILY_CHAT_IDS": "111"}, "mock"),  # no token
        ({"ALERTS_MODE": "telegram", "TELEGRAM_BOT_TOKEN": TOKEN}, "mock"),  # no chat to send to
        ({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_FAMILY_CHAT_IDS": "111"}, "mock"),  # mode not set to telegram
        ({"ALERTS_MODE": "telegram", "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_FAMILY_CHAT_IDS": "111, 222"}, "telegram"),
        ({"ALERTS_MODE": "telegram", "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_DISPATCH_CHAT_ID": "-999"}, "telegram"),
    ],
)
def test_telegram_is_used_only_when_asked_for_and_ready(env, values, mode):
    settings = env(**values)
    assert effective_alerts_mode(settings) == mode
    sink = build_alert_sink(settings)
    assert isinstance(sink, TelegramAlerts if mode == "telegram" else MockAlerts)


def test_the_chat_ids_are_read_from_a_comma_separated_list(env):
    sink = build_alert_sink(env(ALERTS_MODE="telegram", TELEGRAM_BOT_TOKEN=TOKEN,
                                TELEGRAM_FAMILY_CHAT_IDS=" 111 , -222 ,,", TELEGRAM_DISPATCH_CHAT_ID="-999"))
    assert sink._family == ("111", "-222") and sink._dispatch == "-999"


# --- finding the chat ids during setup ---------------------------------------------------------------------------
def test_chats_seen_lists_each_chat_once_with_a_readable_name():
    updates = [
        {"update_id": 1, "message": {"chat": {"id": 111, "type": "private", "first_name": "Priya", "last_name": "S"}}},
        {"update_id": 2, "message": {"chat": {"id": 111, "type": "private", "first_name": "Priya", "last_name": "S"}}},
        {"update_id": 3, "message": {"chat": {"id": -999, "type": "group", "title": "Hera demo dispatcher"}}},
        {"update_id": 4, "edited_message": {"chat": {"id": 333, "type": "private", "username": "dad_s"}}},
        {"update_id": 5, "my_chat_member": {"chat": {"id": -777, "type": "supergroup", "title": "Another"}}},
        {"update_id": 6, "callback_query": {"id": "x"}},  # nothing to read
        {"update_id": 7, "message": "not a dict"},
        "garbage",
    ]
    assert chats_seen(updates) == {
        "111": "Priya S (private)",
        "-999": "Hera demo dispatcher (group)",
        "333": "dad_s (private)",
        "-777": "Another (supergroup)",
    }
    assert chats_seen([]) == {}

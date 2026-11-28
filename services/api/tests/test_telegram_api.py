"""Telegram alerts through the real endpoints: the honest /health check and a ride over the WebSocket that
reaches a fake Telegram. Telegram is a fake server; nothing touches the network or a real bot."""

import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.config import load_settings
from app.main import app, get_alerts
from app.telegram_alerts import TelegramAlerts, TelegramClient, build_alert_sink
from tests.test_ride import PLATE, SAFE, FakeSpeech, utterance_for
from tests.test_telegram import DISPATCH, FAMILY, TOKEN, FakeTelegram, make_sink


@pytest.fixture
def env(monkeypatch):
    for name in ("ALERTS_MODE", "TELEGRAM_BOT_TOKEN", "TELEGRAM_FAMILY_CHAT_IDS", "TELEGRAM_DISPATCH_CHAT_ID",
                 "SARVAM_API_KEY", "WISPR_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app.state, "alerts", None)

    def set_env(**values):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        return load_settings()

    return set_env


def health(client):
    body = client.get("/health").json()
    return body["alerts_mode"], body["providers"]["telegram"]


def test_health_says_telegram_only_when_telegram_will_really_be_used(env):
    client = TestClient(app)
    env(ALERTS_MODE="telegram", TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_FAMILY_CHAT_IDS="111")
    assert health(client) == ("telegram", "ok")


def test_health_says_mock_when_telegram_was_asked_for_but_there_is_no_token(env):
    env(ALERTS_MODE="telegram", TELEGRAM_FAMILY_CHAT_IDS="111")
    assert health(TestClient(app)) == ("mock", "key_not_set")


def test_health_flags_an_error_when_there_is_a_token_but_no_chat_to_send_to(env):
    env(ALERTS_MODE="telegram", TELEGRAM_BOT_TOKEN=TOKEN)
    assert health(TestClient(app)) == ("mock", "error")  # alerts fall back to the mock, and health says so


def test_health_with_a_token_but_the_mock_mode_is_honest_too(env):
    env(TELEGRAM_BOT_TOKEN=TOKEN)
    assert health(TestClient(app)) == ("mock", "ok")


def test_health_reports_what_is_actually_running_and_whether_the_last_delivery_failed(env, monkeypatch):
    env(ALERTS_MODE="mock")  # the setting says mock...
    sink = make_sink(FakeTelegram())
    monkeypatch.setattr(app.state, "alerts", sink)  # ...but a Telegram sink is what is in use
    client = TestClient(app)
    assert health(client)[0] == "telegram"
    sink.last_ok = False
    env(TELEGRAM_BOT_TOKEN=TOKEN)
    assert health(client) == ("telegram", "error")

    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    env(ALERTS_MODE="telegram", TELEGRAM_FAMILY_CHAT_IDS="111")
    assert health(client)[0] == "mock"  # a mock sink is in use, whatever the setting says


def test_the_app_builds_its_sink_from_the_environment_on_first_use(env):
    env(ALERTS_MODE="telegram", TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_FAMILY_CHAT_IDS="111")
    assert app.state.alerts is None
    assert isinstance(get_alerts(), TelegramAlerts)
    assert get_alerts() is get_alerts()  # built once


# --- end to end through the real endpoints ---------------------------------------------------------------------
BODY = {
    "language": "hi-IN", "contacts": [{"label": "Mom"}],
    "wake_text": "chalo meera ride shuru karo", "safe_text": SAFE, "plate": PLATE,
    "origin": {"lat": 12.9352, "lng": 77.6245},
}


@pytest.fixture
def telegram_api(monkeypatch):
    fake = FakeTelegram()
    sink = make_sink(fake)
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "alerts", sink)
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "rides", {})
    return fake, sink, speech


def test_the_silent_alarm_over_the_socket_reaches_the_family_on_telegram(telegram_api):
    fake, sink, speech = telegram_api
    client = TestClient(app)
    ride_id = client.post("/ride/start", json=BODY).json()["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        ws.receive_json(), ws.receive_json()  # status, armed
        ws.send_json(utterance_for(speech, 1, SAFE))
        states = [ws.receive_json()["state"] for _ in range(2)]
    assert states == ["alerting", "countdown"]
    assert {r["chat"] for r in fake.sent("sendMessage")} == set(FAMILY)
    assert speech.translations == []


def test_the_112_message_still_reaches_the_dispatcher_after_the_phone_disconnects(telegram_api, monkeypatch):
    fake, sink, speech = telegram_api
    monkeypatch.setattr(config, "SOS_CANCEL_WINDOW_SECONDS", 0.2)
    monkeypatch.setattr(config, "TICK_SECONDS", 0.05)
    with TestClient(app) as running:
        ride_id = running.post("/ride/start", json=BODY).json()["ride_id"]
        with running.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
            ws.receive_json(), ws.receive_json()
            ws.send_json(utterance_for(speech, 1, "Hera help"))
            ws.receive_json(), ws.receive_json()
        time.sleep(1.0)
    assert len(fake.sent("sendVoice", DISPATCH)) == 3
    assert fake.sent("sendMessage", DISPATCH)[0]["json"]["text"].startswith("🚨 SIMULATED 112")

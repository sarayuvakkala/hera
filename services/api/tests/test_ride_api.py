"""The ride through the real endpoints: POST /ride/start, the /ws/ride WebSocket, POST /ride/end.
Speech is a fake and alerts are the in-memory mock, so no network and no credits."""

import base64
import time

import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.main import app
from app.phrases import SYSTEM_LINES
from app.speech import Transcript
from tests.test_ride import PLATE, SAFE, WAKE, FakeSpeech

BODY = {
    "language": "hi-IN",
    "contacts": [{"label": "Mom"}, {"label": "Priya"}],
    "wake_text": WAKE,
    "safe_text": SAFE,
    "plate": PLATE,
    "origin": {"lat": 12.9352, "lng": 77.6245},
}


@pytest.fixture
def api(monkeypatch):
    speech, alerts = FakeSpeech(), MockAlerts()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", alerts)
    monkeypatch.setattr(app.state, "rides", {})
    return TestClient(app), speech, alerts


def utterance(speech, seq, text, lang="hi-IN"):
    clip = f"clip-{seq}".encode()
    speech.heard[clip] = Transcript(text, lang, 1.0)
    return {"type": "utterance", "seq": seq, "ts": time.time(), "source": "vad",
            "audio_b64": base64.b64encode(clip).decode()}


def start(client):
    response = client.post("/ride/start", json=BODY)
    assert response.status_code == 200, response.text
    return response.json()


def receive(ws, n):
    return [ws.receive_json() for _ in range(n)]


def test_starting_a_ride_returns_an_id_a_socket_url_and_the_announcement(api):
    client, speech, _ = api
    body = start(client)
    assert body["ride_id"].startswith("r_")
    assert body["ws_url"] == f"ws://testserver/ws/ride?ride_id={body['ride_id']}"
    announcement = body["announcement"]
    assert (announcement["voice"], announcement["label"], announcement["codec"]) == ("neutral", "Hera", "mp3")
    assert SYSTEM_LINES["boarding"]["kn-IN"] in base64.b64decode(announcement["audio_b64"]).decode("utf-8")
    assert body["ride_id"] in app.state.rides


def test_a_proxy_that_terminates_https_gets_a_wss_url(api):
    client, _, _ = api
    response = client.post("/ride/start", json=BODY, headers={"x-forwarded-proto": "https", "host": "hera.example.com"})
    assert response.json()["ws_url"].startswith("wss://hera.example.com/ws/ride?ride_id=")


@pytest.mark.parametrize("field", ["wake_text", "safe_text"])
def test_a_phrase_under_three_words_is_refused(api, field):
    client, _, _ = api
    response = client.post("/ride/start", json={**BODY, field: "chalo meera"})
    assert response.status_code == 422
    assert field in response.json()["detail"]


def test_a_ride_without_speech_configured_still_starts_without_an_announcement(api):
    client, speech, _ = api
    from app.speech import KeyNotSet

    speech.fail_speak = KeyNotSet()
    body = start(client)
    assert body["announcement"] is None


def test_an_unknown_ride_is_refused_on_the_socket(api):
    client, _, _ = api
    with client.websocket_connect("/ws/ride?ride_id=nope") as ws:
        assert ws.receive_json()["type"] == "status"
        error = ws.receive_json()
        assert (error["type"], error["code"]) == ("error", "unknown_ride")


def test_the_silent_alarm_over_the_socket_sends_only_sos_events_and_alerts_the_family(api):
    client, speech, alerts = api
    ride_id = start(client)["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        assert ws.receive_json()["type"] == "status"
        assert ws.receive_json() == {"type": "sos_state", "state": "armed"}  # published at the start
        ws.send_json(utterance(speech, 1, SAFE))
        events = receive(ws, 2)
    assert [(e["type"], e["state"]) for e in events] == [("sos_state", "alerting"), ("sos_state", "countdown")]
    assert len(alerts.of_kind("family_alert")) == 1
    assert speech.translations == []  # nothing was translated for the driver


def test_the_simulate_button_asks_the_route_question(api):
    client, _, _ = api
    ride_id = start(client)["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        receive(ws, 2)  # status, armed
        ws.send_json({"type": "simulate", "kind": "detour"})
        events = receive(ws, 3)
    assert [e["type"] for e in events] == ["route_alert", "ask_user", "play_audio"]
    assert (events[0]["kind"], events[0]["state"]) == ("detour", "asking")


def test_speaking_over_the_socket_translates_and_quotes_the_fare(api):
    client, speech, _ = api
    ride_id = start(client)["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        receive(ws, 2)
        ws.send_json(utterance(speech, 1, "Indiranagar metro jaana hai"))
        events = receive(ws, 5)
    assert [e["type"] for e in events] == ["transcript", "play_audio", "fare", "ask_user", "play_audio"]
    assert events[0]["speaker"] == "you" and events[2]["meter"] == 126


def test_location_updates_and_pings_are_accepted_quietly(api):
    client, _, _ = api
    ride_id = start(client)["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        receive(ws, 2)
        ws.send_json({"type": "ping"})
        ws.send_json({"type": "location", "lat": 12.9352, "lng": 77.6245, "ts": 1.0})
        ws.send_json({"type": "simulate", "kind": "long_stop"})
        first = ws.receive_json()  # nothing was said about the ping or the location, so this is the next thing
    assert (first["type"], first["kind"]) == ("route_alert", "long_stop")


def test_bad_messages_get_an_error_and_do_not_break_the_ride(api):
    client, speech, _ = api
    ride_id = start(client)["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        receive(ws, 2)
        ws.send_json({"type": "mystery"})
        assert ws.receive_json()["code"] == "unknown_type"
        ws.send_json({"type": "utterance"})  # missing fields
        assert ws.receive_json()["code"] == "bad_message"
        ws.send_text("this is not json")
        assert ws.receive_json()["code"] == "bad_message"
        ws.send_json({"type": "simulate", "kind": "detour"})  # still works afterwards
        assert ws.receive_json()["type"] == "route_alert"


def test_ending_a_ride_returns_the_summary(api):
    client, speech, _ = api
    ride_id = start(client)["ride_id"]
    summary = client.post("/ride/end", json={"ride_id": ride_id}).json()
    assert summary["fare_locked"] is None
    assert summary["duration_s"] >= 0
    assert summary["alerts"] == []
    assert client.post("/ride/end", json={"ride_id": "nope"}).status_code == 404


def test_the_alarm_keeps_counting_down_after_the_phone_disconnects(api, monkeypatch):
    client, speech, alerts = api
    monkeypatch.setattr(config, "SOS_CANCEL_WINDOW_SECONDS", 0.2)
    monkeypatch.setattr(config, "TICK_SECONDS", 0.05)
    with TestClient(app) as running:  # starts the server's background ticker
        ride_id = start(running)["ride_id"]
        with running.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
            receive(ws, 2)
            ws.send_json(utterance(speech, 1, "Hera help"))
            receive(ws, 2)
        # the phone is gone now: the countdown must still finish on the server
        time.sleep(0.8)
    assert len(alerts.of_kind("family_alert")) == 1
    assert len(alerts.of_kind("simulated_112")) == 1

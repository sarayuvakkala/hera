"""The usage caps and the access code (usage.py): a public link must not be able to spend our credit.
No network and no credits: speech is a fake and alerts are the in-memory mock."""

import base64

import pytest
from fastapi.testclient import TestClient

from app import usage
from app.alerts import MockAlerts
from app.main import app
from app.speech import Transcript
from app.usage import UsageLimits
from tests.test_ride import FakeSpeech
from tests.test_ride_api import BODY, receive, utterance


@pytest.fixture
def api(monkeypatch):
    for name in ("ACCESS_CODE", "RIDES_PER_IP_PER_HOUR", "RIDES_PER_HOUR_TOTAL", "SETUP_CALLS_PER_IP_PER_HOUR",
                 "MAX_LIVE_RIDES", "MAX_UTTERANCES_PER_RIDE", "TRUST_PROXY"):
        monkeypatch.delenv(name, raising=False)
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    monkeypatch.setattr(app.state, "rides", {})
    monkeypatch.setattr(app.state, "utterances", {})
    monkeypatch.setattr(app.state, "usage", UsageLimits())
    return TestClient(app), speech


def ride_start(client, **kwargs):
    return client.post("/ride/start", json=BODY, **kwargs)


def test_nothing_is_limited_beyond_the_defaults_so_a_local_start_just_works(api):
    client, _ = api
    assert ride_start(client).status_code == 200


def test_rides_per_address_are_capped_per_hour(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("RIDES_PER_IP_PER_HOUR", "2")
    assert ride_start(client).status_code == 200
    assert ride_start(client).status_code == 200
    blocked = ride_start(client)
    assert blocked.status_code == 429
    assert blocked.json()["detail"]["code"] == "rate_limited"
    assert int(blocked.headers["retry-after"]) > 0


def test_the_cap_resets_after_an_hour(monkeypatch):
    now = [1000.0]
    limits = UsageLimits(clock=lambda: now[0])
    monkeypatch.setenv("RIDES_PER_IP_PER_HOUR", "1")
    limits.check_ride_start("1.2.3.4", 0)
    with pytest.raises(Exception) as caught:
        limits.check_ride_start("1.2.3.4", 0)
    assert caught.value.status_code == 429
    limits.check_ride_start("5.6.7.8", 0)  # someone else is not affected
    now[0] += usage.WINDOW_SECONDS + 1
    limits.check_ride_start("1.2.3.4", 0)  # the hour has passed


def test_there_is_an_overall_hourly_cap_for_everyone(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("RIDES_PER_HOUR_TOTAL", "2")
    monkeypatch.setenv("TRUST_PROXY", "1")
    assert ride_start(client, headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    assert ride_start(client, headers={"x-forwarded-for": "2.2.2.2"}).status_code == 200
    assert ride_start(client, headers={"x-forwarded-for": "3.3.3.3"}).status_code == 429


def test_a_cap_on_rides_running_at_once(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("MAX_LIVE_RIDES", "1")
    first = ride_start(client).json()
    assert ride_start(client).status_code == 429
    client.post("/ride/end", json={"ride_id": first["ride_id"]})  # an ended ride frees the slot
    assert ride_start(client).status_code == 200


def test_the_forwarded_address_counts_only_when_the_proxy_is_trusted(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("RIDES_PER_IP_PER_HOUR", "1")
    assert ride_start(client, headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    # Not trusted: the header is ignored, so a second "different" address is still the same visitor.
    assert ride_start(client, headers={"x-forwarded-for": "2.2.2.2"}).status_code == 429
    monkeypatch.setenv("TRUST_PROXY", "1")
    assert ride_start(client, headers={"x-forwarded-for": "2.2.2.2"}).status_code == 200


def test_the_access_code_is_required_when_set(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("ACCESS_CODE", "open-sesame")
    assert ride_start(client).status_code == 401
    assert ride_start(client, headers={"x-access-code": "wrong"}).status_code == 401
    assert ride_start(client, headers={"x-access-code": "open-sesame"}).status_code == 200
    assert client.post("/ride/start?access_code=open-sesame", json=BODY).status_code == 200


def test_the_access_code_also_guards_the_setup_checks(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("ACCESS_CODE", "open-sesame")
    body = {"audio_b64": base64.b64encode(b"x").decode(), "wake_text": "chalo meera ride shuru"}
    assert client.post("/wake/check", json=body).status_code == 401


def test_setup_checks_are_capped_per_address(api, monkeypatch):
    client, speech = api
    speech.heard[b"x"] = Transcript("chalo meera ride shuru", "hi-IN", 1.0)
    monkeypatch.setenv("SETUP_CALLS_PER_IP_PER_HOUR", "1")
    body = {"audio_b64": base64.b64encode(b"x").decode(), "wake_text": "chalo meera ride shuru"}
    assert client.post("/wake/check", json=body).status_code == 200
    assert client.post("/wake/check", json=body).status_code == 429


def test_health_and_the_demo_ride_are_never_limited_or_locked(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("ACCESS_CODE", "open-sesame")
    monkeypatch.setenv("RIDES_PER_IP_PER_HOUR", "1")
    monkeypatch.setenv("SETUP_CALLS_PER_IP_PER_HOUR", "1")
    for _ in range(5):
        assert client.get("/health").status_code == 200
        assert client.get("/demo/ride").status_code == 200


def test_a_ride_stops_spending_after_its_sentence_limit(api, monkeypatch):
    client, speech = api
    monkeypatch.setenv("MAX_UTTERANCES_PER_RIDE", "2")
    ride = ride_start(client).json()
    with client.websocket_connect(f"/ws/ride?ride_id={ride['ride_id']}") as ws:
        ws.receive_json()  # providers status
        for seq in (1, 2, 3):
            ws.send_json(utterance(speech, seq, "hello there friend"))
        seen = []
        for _ in range(40):
            event = ws.receive_json()
            seen.append(event)
            if event.get("type") == "error" and event.get("code") == "rate_limited":
                break
        assert any(e.get("code") == "rate_limited" for e in seen)

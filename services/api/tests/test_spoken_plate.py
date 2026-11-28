"""A number plate said out loud: the parser, and the /plate/read endpoint with a fake speech service."""

import base64
import logging

import pytest
from fastapi.testclient import TestClient

from app.alerts import MockAlerts
from app.main import app
from app.speech import KeyNotSet, Transcript
from app.spoken_plate import plate_from_speech
from tests.test_ride import FakeSpeech


@pytest.mark.parametrize("said, plate", [
    ("KA 05 AB 1234", "KA05AB1234"),
    ("ka05ab1234", "KA05AB1234"),
    ("K A 0 5 A B 1 2 3 4", "KA05AB1234"),
    ("K A zero five A B one two three four", "KA05AB1234"),
    ("KA oh five AB one two three four", "KA05AB1234"),
    ("के ए शून्य पाँच ए बी एक दो तीन चार", "KA05AB1234"),
    ("के ए शून्य पांच ए बी एक दो तीन चार।", "KA05AB1234"),
    ("केए 05 एबी 1234", "KA05AB1234"),
    ("केए ०५ एबी १२३४", "KA05AB1234"),
    ("के ए ज़ीरो फाइव ए बी वन टू थ्री फोर", "KA05AB1234"),
    ("KA zero five AB double two three four", "KA05AB2234"),
    ("KA05 AB triple one 2", "KA05AB1112"),
    ("मेरी गाड़ी का नंबर KA 01 A 4321 है", "KA01A4321"),
    ("TS 09 EA 1234", "TS09EA1234"),
    ("KA 5 AB 7", "KA05AB7"),
])
def test_a_plate_said_in_the_usual_ways_is_read(said, plate):
    assert plate_from_speech(said) == plate


@pytest.mark.parametrize("said", [
    "", "hello there", "Indiranagar metro jaana hai", "ZZ 05 AB 1234",  # no such state code
    "KA 05", "one two three four", "मुझे मेट्रो जाना है",
])
def test_things_that_are_not_a_plate_give_nothing(said):
    assert plate_from_speech(said) is None


# --- /plate/read -----------------------------------------------------------------------------------------
@pytest.fixture
def api(monkeypatch):
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    return TestClient(app), speech


def clip(speech, text):
    wav = b"clip:" + text.encode()
    speech.heard[wav] = Transcript(text, "hi-IN", 1.0)
    return base64.b64encode(wav).decode()


def test_she_says_the_plate_and_gets_it_back(api):
    client, speech = api
    response = client.post("/plate/read", json={"audio_b64": clip(speech, "के ए शून्य पाँच ए बी एक दो तीन चार")})
    assert response.status_code == 200 and response.json() == {"plate": "KA05AB1234"}


def test_something_that_is_not_a_plate_gives_null_not_an_error(api):
    client, speech = api
    response = client.post("/plate/read", json={"audio_b64": clip(speech, "indiranagar metro jaana hai")})
    assert response.status_code == 200 and response.json() == {"plate": None}


@pytest.mark.parametrize("body, status, code", [
    ({"audio_b64": "###not base64###"}, 422, "bad_audio"),
    ({"audio_b64": ""}, 422, "empty_recording"),
])
def test_bad_audio_is_a_clear_error(api, body, status, code):
    client, _ = api
    response = client.post("/plate/read", json=body)
    assert response.status_code == status and response.json()["detail"]["code"] == code


def test_with_no_speech_key_it_says_key_not_set(monkeypatch):
    for name in ("SARVAM_API_KEY", "WISPR_API_KEY", "TELEGRAM_BOT_TOKEN", "ALERTS_MODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app.state, "speech", None)
    response = TestClient(app).post("/plate/read", json={"audio_b64": base64.b64encode(b"x").decode()})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "key_not_set"


def test_what_she_said_is_never_logged(api, caplog):
    client, speech = api
    with caplog.at_level(logging.INFO):
        client.post("/plate/read", json={"audio_b64": clip(speech, "K A zero five A B one two three four")})
    text = " ".join(r.getMessage() for r in caplog.records)
    assert "KA05AB1234" not in text and "zero five" not in text and "1234" not in text

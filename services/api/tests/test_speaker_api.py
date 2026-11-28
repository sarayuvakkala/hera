"""Speaker verification through the real endpoints: /setup/enroll, /wake/check, /ride/start, the WebSocket,
/health and startup. The model is a fake (see speaker_fakes.py); everything else is the real code."""

import asyncio
import base64
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.main import app
from app.speaker import SpeakerService, decode_voiceprint
from app.speech import Transcript
from tests.speaker_fakes import MODEL_NAME, FakeModel, loaded_service, make_wav
from tests.test_ride import PLATE, SAFE, FakeSpeech, utterance_for

WAKE = "chalo meera ride shuru karo"
HER, OTHER = 0, 3  # two different voices


def error(response):
    return response.json()["detail"]


def reading(voice, n=3, seed0=10):
    return [("clips", (f"r{i}.wav", make_wav(voice, 4.0, seed=seed0 + i), "audio/wav")) for i in range(n)]


@pytest.fixture
def api(monkeypatch):
    speech, service = FakeSpeech(), asyncio.run(loaded_service())
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    monkeypatch.setattr(app.state, "rides", {})
    monkeypatch.setattr(app.state, "speaker", service)
    return TestClient(app), speech, service


def enroll(client, voice=HER):
    response = client.post("/setup/enroll", files=reading(voice), data={"consent": "true"})
    assert response.status_code == 200, response.text
    return response.json()["voiceprint"]


def wake(client, speech, voice, text=WAKE, voiceprint=None, lang="hi-IN", seed=50, seconds=2.0):
    clip = make_wav(voice, seconds, seed=seed)
    speech.heard[clip] = Transcript(text, lang, 1.0)
    return client.post("/wake/check", json={"audio_b64": base64.b64encode(clip).decode(), "wake_text": WAKE,
                                            "voiceprint": voiceprint})


# --- /health ----------------------------------------------------------------------------------------------------
def health(client):
    return client.get("/health").json()["providers"]["speaker_model"]


def test_health_says_loaded_only_when_the_model_is_loaded(api):
    client, _, _ = api
    assert health(client) == "loaded"


@pytest.mark.parametrize("state", ["none", "not_started", "failed", "off"])
def test_health_says_fallback_in_every_other_case(monkeypatch, state):
    service = {
        "none": None,
        "not_started": SpeakerService(loader=lambda: FakeModel(), mode="auto"),
        "failed": SpeakerService(loader=lambda: (_ for _ in ()).throw(ImportError("no torch")), mode="auto"),
        "off": SpeakerService(loader=lambda: FakeModel(), mode="off"),
    }[state]
    if state in ("failed", "off"):
        asyncio.run(service.load())
    monkeypatch.setattr(app.state, "speaker", service)
    assert health(TestClient(app)) == "fallback"


# --- /setup/enroll ---------------------------------------------------------------------------------------------------
def test_enrolling_returns_a_voiceprint_made_from_her_clips(api):
    client, _, _ = api
    body = client.post("/setup/enroll", files=reading(HER), data={"consent": "true"}).json()
    assert body["voice_id"] is None and body["cloning"] == "unavailable"
    vp = decode_voiceprint(body["voiceprint"])
    assert vp.model == MODEL_NAME and vp.genuine > 0.9 and vp.impostor < 0.2 and vp.references == 5
    assert body["voice_check"] == "ok"


def test_two_enrolments_of_the_same_voice_agree_and_different_voices_differ(api):
    client, _, _ = api
    a, b, c = (decode_voiceprint(enroll(client, v)) for v in (HER, HER, OTHER))
    from app.speaker import cosine

    assert cosine(a.embedding, b.embedding) > 0.95 and cosine(a.embedding, c.embedding) < 0.2


def test_enrolling_without_a_loaded_model_carries_on_with_no_voiceprint(monkeypatch):
    monkeypatch.setattr(app.state, "speaker", SpeakerService(loader=lambda: FakeModel(), mode="auto"))
    body = TestClient(app).post("/setup/enroll", files=reading(HER), data={"consent": "true"}).json()
    assert body == {"voiceprint": None, "voice_id": None, "cloning": "unavailable", "voice_sample": None,
                    "voice_check": "unavailable"}


def test_enrolling_with_unreadable_clips_is_a_clear_error(api):
    client, _, _ = api
    files = [("clips", (f"r{i}.wav", b"junk", "audio/wav")) for i in range(3)]
    response = client.post("/setup/enroll", files=files, data={"consent": "true"})
    assert response.status_code == 422 and error(response)["code"] == "bad_audio"


def test_enrolling_with_clips_that_are_too_short_says_so(api):
    client, _, _ = api
    files = [("clips", (f"r{i}.wav", make_wav(HER, 0.8), "audio/wav")) for i in range(3)]
    response = client.post("/setup/enroll", files=files, data={"consent": "true"})
    assert response.status_code == 422 and error(response)["code"] == "recording_too_short"


def test_clips_that_make_no_reliable_voiceprint_do_not_block_setup(api):
    """Three clips that do not sound like one voice: setup still goes through, with no voiceprint
    (rides fall back to language routing) and an honest flag, instead of a dead end she cannot get past."""
    client, _, _ = api
    files = [("clips", (f"r{v}.wav", make_wav(v, 4.0), "audio/wav")) for v in (0, 1, 2)]
    response = client.post("/setup/enroll", files=files, data={"consent": "true"})
    assert response.status_code == 200
    body = response.json()
    assert body["voiceprint"] is None and body["voice_check"] == "unreliable"


def test_enrolling_still_needs_consent_when_the_model_is_loaded(api):
    client, _, _ = api
    assert error(client.post("/setup/enroll", files=reading(HER)))["code"] == "consent_required"


def test_a_slow_model_during_enrolment_means_no_voiceprint_not_an_error(monkeypatch):
    service = asyncio.run(loaded_service(FakeModel(delay=0.4)))
    monkeypatch.setattr(app.state, "speaker", service)
    monkeypatch.setattr(config, "SPEAKER_ENROLL_TIMEOUT_SECONDS", 0.05)
    body = TestClient(app).post("/setup/enroll", files=reading(HER), data={"consent": "true"}).json()
    assert body["voiceprint"] is None
    time.sleep(1.5)  # let the abandoned work finish


# --- /wake/check -------------------------------------------------------------------------------------------------------------
def test_her_voice_saying_the_wake_phrase_matches_and_reports_the_score(api):
    client, speech, _ = api
    body = wake(client, speech, HER, voiceprint=enroll(client)).json()
    assert body["matched"] is True and body["text_score"] == 100
    assert body["similarity"] >= config.WAKE_SIMILARITY_MIN and body["similarity"] == round(body["similarity"], 3)


def test_another_voice_saying_the_same_words_does_not_wake_hera(api):
    client, speech, _ = api
    body = wake(client, speech, OTHER, voiceprint=enroll(client)).json()
    assert body["matched"] is False and body["text_score"] == 100 and body["similarity"] < 0.1


def test_her_voice_saying_something_else_does_not_wake_hera(api):
    client, speech, _ = api
    body = wake(client, speech, HER, text="turn left at the temple", voiceprint=enroll(client)).json()
    assert body["matched"] is False and body["similarity"] > 0.9 and body["text_score"] < 80


def test_her_voice_counts_even_when_the_language_detector_says_kannada(api):
    # the voice check REPLACES language routing: the language no longer decides who is speaking
    client, speech, _ = api
    assert wake(client, speech, HER, voiceprint=enroll(client), lang="kn-IN").json()["matched"] is True


def test_without_a_voiceprint_it_is_words_and_language_as_before(api):
    client, speech, _ = api
    body = wake(client, speech, OTHER).json()
    assert body == {"matched": True, "similarity": None, "text_score": 100}
    assert wake(client, speech, OTHER, lang="kn-IN").json()["matched"] is False  # the driver's language


def test_a_bad_voiceprint_is_refused_before_any_speech_is_spent(api):
    client, speech, _ = api
    for bad in ("!!!", base64.b64encode(b"{}").decode()):
        response = wake(client, speech, HER, voiceprint=bad)
        assert response.status_code == 422 and error(response)["code"] == "bad_voiceprint"
    other_model = enroll(client).replace("", "")
    import json

    payload = json.loads(base64.b64decode(other_model))
    payload["m"] = "another-model"
    stale = base64.b64encode(json.dumps(payload).encode()).decode()
    response = wake(client, speech, HER, voiceprint=stale)
    assert response.status_code == 422 and "different model" in error(response)["message"]
    assert speech.transcribed == []


def test_a_voiceprint_is_ignored_while_the_model_is_not_loaded(api, monkeypatch):
    client, speech, _ = api
    vp = enroll(client)
    monkeypatch.setattr(app.state, "speaker", SpeakerService(loader=lambda: FakeModel(), mode="auto"))
    body = wake(client, speech, OTHER, voiceprint=vp).json()
    assert body["similarity"] is None and body["matched"] is True  # language routing, as the fallback says


def test_a_slow_model_means_the_wake_check_falls_back_to_language(monkeypatch, api):
    client, speech, _ = api
    vp = enroll(client)
    monkeypatch.setattr(app.state, "speaker", asyncio.run(loaded_service(FakeModel(delay=0.4))))
    monkeypatch.setattr(config, "SPEAKER_TIMEOUT_SECONDS", 0.05)
    began = time.perf_counter()
    body = wake(client, speech, OTHER, voiceprint=vp).json()
    assert time.perf_counter() - began < 0.35
    assert body["similarity"] is None and body["matched"] is True
    time.sleep(1.0)


# --- /ride/start and the ride ------------------------------------------------------------------------------------------------
RIDE = {"language": "hi-IN", "contacts": [{"label": "Mom"}], "wake_text": WAKE, "safe_text": SAFE, "plate": PLATE,
        "origin": {"lat": 12.9352, "lng": 77.6245}}


def alarm_events(ws, seconds=0.4):
    """Whatever the socket sends in the next moments (the TestClient socket has no timeout, so ask for 2)."""
    return [ws.receive_json() for _ in range(2)]


def test_a_stale_voiceprint_never_stops_a_ride_from_starting(api):
    client, _, _ = api
    response = client.post("/ride/start", json={**RIDE, "voiceprint": "garbage"})
    assert response.status_code == 200


def test_in_a_ride_only_her_voice_sets_off_the_silent_alarm(api):
    client, speech, _ = api
    vp = enroll(client)
    ride_id = client.post("/ride/start", json={**RIDE, "voiceprint": vp}).json()["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        ws.receive_json(), ws.receive_json()  # status, armed

        def say(voice, seq):
            clip = make_wav(voice, 2.0, seed=70 + seq)
            speech.heard[clip] = Transcript(SAFE, "hi-IN", 1.0)
            ws.send_json({"type": "utterance", "seq": seq, "ts": time.time(), "source": "vad",
                          "audio_b64": base64.b64encode(clip).decode()})

        say(OTHER, 1)  # someone else says the secret phrase: nothing happens
        say(HER, 2)  # she says it: the alarm
        states = [ws.receive_json()["state"] for _ in range(2)]
    assert states == ["alerting", "countdown"]
    assert len(app.state.alerts.of_kind("family_alert")) == 1  # only one alarm: the first utterance did nothing


def test_a_ride_without_a_voiceprint_still_works_by_language(api):
    client, speech, _ = api
    ride_id = client.post("/ride/start", json=RIDE).json()["ride_id"]
    with client.websocket_connect(f"/ws/ride?ride_id={ride_id}") as ws:
        ws.receive_json(), ws.receive_json()
        ws.send_json(utterance_for(speech, 1, SAFE))  # not real WAV audio: the judge must not care
        assert [ws.receive_json()["state"] for _ in range(2)] == ["alerting", "countdown"]


# --- startup ------------------------------------------------------------------------------------------------------------------
def test_the_app_answers_straight_away_while_the_model_is_still_loading(monkeypatch):
    gate = threading.Event()

    def slow_loader():
        gate.wait(10)
        return FakeModel()

    monkeypatch.setattr(app.state, "speaker", SpeakerService(loader=slow_loader, mode="auto"))
    monkeypatch.setattr(app.state, "rides", {})
    began = time.perf_counter()
    with TestClient(app) as running:  # startup runs here
        assert time.perf_counter() - began < 1.0  # it did not wait for the model
        assert running.get("/health").status_code == 200
        assert health(running) == "fallback"  # still loading
        gate.set()
        for _ in range(50):
            if health(running) == "loaded":
                break
            time.sleep(0.05)
        assert health(running) == "loaded"


def test_a_model_that_fails_to_load_does_not_stop_the_app(monkeypatch):
    def broken():
        raise OSError("no network")

    service = SpeakerService(loader=broken, mode="auto")
    monkeypatch.setattr(app.state, "speaker", service)
    monkeypatch.setattr(app.state, "rides", {})
    with TestClient(app) as running:
        time.sleep(0.3)
        assert running.get("/health").status_code == 200 and health(running) == "fallback"
    assert service.status == "fallback" and "OSError" in service.error

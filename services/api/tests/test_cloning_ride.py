"""Voice cloning in the ride and the API: only HER voice is cloned (never the driver's), with her consent; boarding,
fare, route, alarm and 112 stay in the plain app voice. Sarvam is a fake."""

import asyncio
import base64
import dataclasses

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.audio import read_wav
from app.cloning import check_reference
from app.main import app
from app.ride import RideState
from app.speech import Audio, SarvamClient, SpeechError, SpeechService, Translation
from tests.speaker_fakes import make_audio, make_wav
from tests.test_end_phrase import RIDE
from tests.test_ride import HI, KN, SAFE, WAKE, FakeSpeech, started, trigger_sos, types

HER_SAMPLE = make_wav(0, 9.0, seed=1)  # a 9 s sample
TRANSLATION = Translation("मुझे मेट्रो जाना है", "hi-IN", "kn-IN", "ನನಗೆ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು", "machine")


def run(coro):
    return asyncio.run(coro)


def service_with(handler, key="test-key"):
    return SpeechService(SarvamClient(key, transport=httpx.MockTransport(handler), backoff=0), cache=None)


def clone_ok(seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        if request.url.path == "/voices/clone":
            return httpx.Response(200, json={"audio_b64": base64.b64encode(b"CLONED").decode(), "request_id": "x"})
        return httpx.Response(200, json={"audios": [base64.b64encode(b"NEUTRAL").decode()]})

    return handler


# --- in the ride ----------------------------------------------------------------------------------------------------------
DRIVER_CLIP = make_wav(2, 4.0, seed=9)


async def cloning_ride():
    h = await started()
    h.speech.can_clone = True
    h.ride.cfg = dataclasses.replace(h.ride.cfg, voice_sample=HER_SAMPLE)
    return h


async def say_with_audio(h, text, lang, audio):
    """Like Harness.say, but the utterance carries real audio the ride may use as the driver's reference."""
    from app.models import UtteranceEvent
    from app.speech import Transcript

    h._n += 1
    h.speech.heard[audio] = Transcript(text, lang, 1.0)
    event = UtteranceEvent(seq=h._n, ts=h.clock(), source="vad", audio_b64=base64.b64encode(audio).decode())
    return await h.ride.handle_utterance(event)


def play(events):
    """The translated sentences (not the fare or route announcements, which are always the neutral app voice)."""
    return [e for e in events if e["type"] == "play_audio" and e["label"] == "Translated · AI voice"]


async def test_her_sentence_to_the_driver_is_in_her_cloned_voice():
    h = await cloning_ride()
    events = await h.say("मुझे मेट्रो जाना है")
    (clip,) = play(events)
    assert clip["voice"] == "cloned" and clip["label"] == "Translated · AI voice" and clip["target"] == "speaker"
    assert h.speech.cloned[0][1:] == (KN, HER_SAMPLE)


async def test_the_driver_is_never_cloned_even_when_she_has_a_sample():
    h = await cloning_ride()
    await h.say("मुझे मेट्रो जाना है")  # her destination (cloned)
    h.speech.cloned.clear()
    events = await say_with_audio(h, "ಮೀಟರ್ ಹಾಕಿದ್ದೇನೆ", KN, DRIVER_CLIP)
    (clip,) = play(events)
    assert clip["voice"] == "neutral" and clip["target"] == "earphone" and clip["label"] == "Translated · AI voice"
    assert h.speech.cloned == []  # no cloning call at all for his words


async def test_his_audio_is_not_kept_after_the_reply():
    h = await cloning_ride()
    await say_with_audio(h, "ಮೀಟರ್ ಹಾಕಿದ್ದೇನೆ", KN, DRIVER_CLIP)
    assert not any(isinstance(v, bytes) and len(v) > 5000 for v in vars(h.ride).values())
    assert h.ride.cfg.voice_sample == HER_SAMPLE  # only her own sample lives on, for the ride


async def test_with_no_sample_everything_is_neutral():
    h = await started()
    h.speech.can_clone = True
    events = await h.say("मुझे मेट्रो जाना है")
    assert {e["voice"] for e in play(events)} == {"neutral"} and h.speech.cloned == []
    events = await say_with_audio(h, "ಮೀಟರ್", KN, DRIVER_CLIP)
    assert {e["voice"] for e in play(events)} == {"neutral"} and h.speech.cloned == []


async def test_a_clone_that_fails_still_gives_a_labelled_neutral_reply():
    h = await cloning_ride()
    h.speech.clone_fails = True
    (clip,) = play(await h.say("मुझे मेट्रो जाना है"))
    assert clip["voice"] == "neutral" and clip["label"] == "Translated · AI voice"


async def test_the_boarding_announcement_is_never_cloned():
    from tests.test_ride import Harness

    h = Harness()
    h.speech.can_clone = True
    h.ride.cfg = dataclasses.replace(h.ride.cfg, voice_sample=HER_SAMPLE)
    events = await h.ride.start()
    assert {e["voice"] for e in events if e["type"] == "play_audio"} == {"neutral"} and h.speech.cloned == []


async def test_the_silent_alarm_and_the_simulated_112_message_are_never_cloned():
    h = await cloning_ride()
    events = await trigger_sos(h)
    assert play(events) == []
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS + 1)
    await h.ride.tick()
    await h.ride.drain()
    assert h.speech.cloned == []


async def test_ending_the_ride_by_voice_is_not_cloned():
    h = await cloning_ride()
    await h.say("chalo meera ride khatam")
    assert h.ride.state is RideState.ENDED and h.speech.cloned == []


# --- the API ------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def api(monkeypatch):
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    monkeypatch.setattr(app.state, "rides", {})
    return TestClient(app), speech


def enroll(client, clips=None):
    clips = clips or [make_wav(0, 4.0, seed=i) for i in range(3)]
    return client.post("/setup/enroll", data={"consent": "true"},
                       files=[("clips", (f"c{i}.wav", c, "audio/wav")) for i, c in enumerate(clips)])


def b64(raw):
    return base64.b64encode(raw).decode()


def test_enrolling_returns_her_cloning_sample_when_the_speech_key_is_set(api):
    client, speech = api
    speech.can_clone = True
    body = enroll(client).json()
    assert body["cloning"] == "ok" and body["voice_id"] is None
    sample = read_wav(base64.b64decode(body["voice_sample"]))
    assert 9 < len(sample) / 16000 <= config.CLONE_MAX_REFERENCE_SECONDS


def test_without_a_speech_key_there_is_no_cloning_sample(api):
    client, speech = api
    body = enroll(client).json()
    assert body["cloning"] == "unavailable" and body["voice_sample"] is None


def test_clips_too_short_to_clone_from_mean_no_sample_but_enrolling_goes_on(api):
    client, speech = api
    speech.can_clone = True
    body = enroll(client, [make_wav(0, 0.7, seed=i) for i in range(3)]).json()
    assert body["cloning"] == "unavailable" and body["voice_sample"] is None


def test_enrolling_still_needs_consent_before_a_sample_is_made(api):
    client, speech = api
    speech.can_clone = True
    response = client.post("/setup/enroll", files=[("clips", ("c.wav", make_wav(0, 4.0), "audio/wav"))] * 3)
    assert response.status_code == 422 and "voice_sample" not in response.text


def ride_cfg(client, **extra):
    ride_id = client.post("/ride/start", json={**RIDE, **extra}).json()["ride_id"]
    return app.state.rides[ride_id].cfg


def test_a_ride_uses_her_sample_only_with_her_consent(api):
    client, _ = api
    assert ride_cfg(client, voice_sample=b64(HER_SAMPLE), clone_consent=True).voice_sample is not None
    assert ride_cfg(client, voice_sample=b64(HER_SAMPLE), clone_consent=False).voice_sample is None
    assert ride_cfg(client, voice_sample=b64(HER_SAMPLE)).voice_sample is None
    assert ride_cfg(client, clone_consent=True).voice_sample is None


@pytest.mark.parametrize("sample", ["!!!not base64", b64(b"junk"), b64(make_wav(0, 1.0))])
def test_a_damaged_or_too_short_sample_never_stops_a_ride(api, sample):
    client, _ = api
    response = client.post("/ride/start", json={**RIDE, "voice_sample": sample, "clone_consent": True})
    assert response.status_code == 200
    assert app.state.rides[response.json()["ride_id"]].cfg.voice_sample is None


def test_there_is_no_setting_that_turns_the_drivers_voice_cloning_on():
    assert not hasattr(config.load_settings(), "clone_driver_voice")


def test_the_cloning_sample_is_not_in_the_health_output_or_the_logs(api, caplog):
    client, speech = api
    speech.can_clone = True
    sample = enroll(client).json()["voice_sample"]
    assert sample[:60] not in client.get("/health").text
    assert sample[:60] not in caplog.text


async def test_the_fare_and_route_announcements_stay_in_the_neutral_voice():
    h = await cloning_ride()
    events = await h.say("मुझे मेट्रो जाना है")  # her destination: translated (cloned) + the fare announcement (neutral)
    announcements = [e for e in events if e["type"] == "play_audio" and e["label"] != "Translated · AI voice"]
    assert announcements and {e["voice"] for e in announcements} == {"neutral"}
    assert len(h.speech.cloned) == 1  # only her sentence was cloned

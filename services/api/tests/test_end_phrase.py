"""Her own end-of-ride phrase: recorded in setup (optional), sent to /ride/start, used by the ride.
Without it, the built-in words ("<wake phrase> ride khatam") still end the ride."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.main import app
from app.matching import validate_enrollment
from app.ride import RideState, VoiceResult
from tests.test_ride import HI, KN, SAFE, WAKE, FakeSpeech, ScriptedVoice, started, trigger_sos
from tests.test_setup_api import SAFE_DEV, WAKE_DEV, clips, error, hear, record, three

END = "shaam ko chai peene chalenge"  # her own end phrase (distinct from WAKE and SAFE)
END_DEV = "शाम को चाय पीने चलेंगे"


async def with_end(**kwargs):
    h = await started(**kwargs)
    h.ride.cfg = dataclasses.replace(h.ride.cfg, end_text=END)
    return h


# --- the enrolment rules -------------------------------------------------------------------------
def test_no_end_phrase_means_none_and_nothing_changes():
    result = validate_enrollment(three(WAKE), three(SAFE))
    assert result.accepted and result.end_text is None


def test_a_good_end_phrase_is_accepted_and_returned():
    result = validate_enrollment(three(WAKE), three(SAFE), three(END))
    assert result.accepted and result.end_text == END and result.wake_text == WAKE and result.safe_text == SAFE


@pytest.mark.parametrize("end, reason", [
    (three("shaam ko"), "too_short"),
    (["shaam ko chai peene chalenge", "mausam bahut accha hai aaj", "kal office jaana hai mujhe"], "not_consistent"),
    (three("haan theek hai ok"), "too_similar"),  # built-in yes words
    (three("hera cancel kar do ji"), "too_similar"),  # a built-in command
    (three(SAFE), "too_similar"),  # the same as her safe phrase
    (three(WAKE), "too_similar"),  # the same as her wake phrase
    (three("chalo meera ride khatam karo"), "too_similar"),  # almost her wake phrase
    (three("main das minute mein pahunch jaungi"), "too_similar"),  # everyday speech
    ([], "not_consistent"),
])
def test_a_bad_end_phrase_is_refused_with_the_same_reasons_as_the_others(end, reason):
    result = validate_enrollment(three(WAKE), three(SAFE), end)
    assert not result.accepted and result.reason == reason and result.end_text is None


# --- /setup/phrases ------------------------------------------------------------------------------------
@pytest.fixture
def api(monkeypatch):
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    monkeypatch.setattr(app.state, "rides", {})
    return TestClient(app), speech


def record_end(speech, texts):
    for i, text in enumerate(texts, 1):
        hear(speech, f"e{i}".encode(), text)
    return clips("end", "e")


def test_three_end_recordings_come_back_as_end_text(api):
    client, speech = api
    files = record(speech, three(WAKE_DEV), three(SAFE_DEV)) + record_end(speech, three(END_DEV))
    body = client.post("/setup/phrases", files=files).json()
    assert body["accepted"] is True and body["end_text"] == END_DEV and body["reason"] is None
    assert len(speech.transcribed) == 9  # every clip once


def test_without_end_recordings_it_works_as_before_and_end_text_is_null(api):
    client, speech = api
    body = client.post("/setup/phrases", files=record(speech, three(WAKE_DEV), three(SAFE_DEV))).json()
    assert body["accepted"] is True and body["end_text"] is None
    assert len(speech.transcribed) == 6


def test_the_end_field_is_accepted_with_brackets_too(api):
    client, speech = api
    files = record(speech, three(WAKE_DEV), three(SAFE_DEV)) + [("end[]", f[1]) for f in record_end(speech, three(END_DEV))]
    assert client.post("/setup/phrases", files=files).json()["end_text"] == END_DEV


@pytest.mark.parametrize("n", [1, 2, 4])
def test_end_recordings_must_be_exactly_three_when_sent(api, n):
    client, speech = api
    files = record(speech, three(WAKE_DEV), three(SAFE_DEV)) + clips("end", "e", n)
    response = client.post("/setup/phrases", files=files)
    assert response.status_code == 422 and error(response)["code"] == "wrong_number_of_recordings"


def test_a_rejected_end_phrase_is_a_normal_200_with_a_reason_and_no_phrases(api):
    client, speech = api
    files = record(speech, three(WAKE_DEV), three(SAFE_DEV)) + record_end(speech, three(SAFE_DEV))
    body = client.post("/setup/phrases", files=files).json()
    assert (body["accepted"], body["reason"], body["field"]) == (False, "too_similar", "end")
    assert body["wake_text"] is None and body["safe_text"] is None and body["end_text"] is None
    assert "end phrase" in body["message"]


# --- /ride/start ---------------------------------------------------------------------------------------
RIDE = {"language": "hi-IN", "contacts": [{"label": "Mom"}], "wake_text": WAKE, "safe_text": SAFE, "plate": "KA05AB1234",
        "origin": {"lat": 12.9352, "lng": 77.6245}}


def test_a_ride_can_start_with_or_without_an_end_phrase(api):
    client, _ = api
    assert client.post("/ride/start", json=RIDE).status_code == 200
    assert client.post("/ride/start", json={**RIDE, "end_text": END}).status_code == 200


def test_a_too_short_end_phrase_is_a_422_but_a_missing_one_is_fine(api):
    client, _ = api
    response = client.post("/ride/start", json={**RIDE, "end_text": "bye bye"})
    assert response.status_code == 422 and "end_text" in response.json()["detail"]
    assert client.post("/ride/start", json={**RIDE, "end_text": None}).status_code == 200


def test_the_ride_really_gets_her_end_phrase(api):
    client, _ = api
    ride_id = client.post("/ride/start", json={**RIDE, "end_text": END}).json()["ride_id"]
    assert app.state.rides[ride_id].cfg.end_text == END


# --- in the ride ---------------------------------------------------------------------------------------------------
async def test_her_own_end_phrase_ends_the_ride():
    h = await with_end()
    await h.say(END)
    assert h.ride.state is RideState.ENDED


async def test_her_end_phrase_is_not_translated_to_the_driver():
    h = await with_end()
    await h.say(END)
    assert h.speech.translations == []


async def test_the_end_phrase_is_heard_in_another_script_too():
    h = await with_end()
    await h.say("शाम को चाय पीने चलेंगे")
    assert h.ride.state is RideState.ENDED


async def test_the_driver_saying_her_end_phrase_does_not_end_the_ride():
    h = await with_end()
    assert await h.say(END, KN) == []
    assert h.ride.state is RideState.RIDING


async def test_another_voice_in_her_language_does_not_end_it_either():
    voice = ScriptedVoice({END: VoiceResult("driver", 0.1)})
    h = await with_end(voice=voice)
    await h.say(END)
    assert h.ride.state is RideState.RIDING


async def test_a_weak_match_of_her_voice_does_not_end_it():
    voice = ScriptedVoice({END: VoiceResult("you", config.END_SIMILARITY_MIN - 0.05)})
    h = await with_end(voice=voice)
    await h.say(END)
    assert h.ride.state is RideState.RIDING


async def test_her_real_voice_on_a_phone_does_end_it():
    """A live test scored her own end phrase at 0.50 and 0.5x on a phone: the bar is 0.60 so a good take ends the ride."""
    voice = ScriptedVoice({END: VoiceResult("you", 0.62)})
    h = await with_end(voice=voice)
    await h.say(END)
    assert h.ride.state is RideState.ENDED


async def test_she_cannot_end_the_ride_with_her_end_phrase_during_an_alarm():
    h = await with_end()
    await trigger_sos(h)
    await h.say(END)
    assert h.ride.state is RideState.RIDING


async def test_before_the_ride_starts_the_end_phrase_does_nothing():
    h = await with_end()
    h.ride.state = RideState.IDLE
    await h.say(END)
    assert h.ride.state is RideState.IDLE


async def test_normal_talk_and_other_phrases_do_not_end_the_ride():
    h = await with_end()
    for text in ("शाम को मौसम अच्छा है", "here is the signal", SAFE.replace("amma", "papa") + " nahi"):
        await h.say(text)
    assert h.ride.state is not RideState.ENDED


async def test_the_built_in_words_still_end_the_ride_when_she_has_an_end_phrase():
    h = await with_end()
    await h.say("chalo meera ride khatam")
    assert h.ride.state is RideState.ENDED


async def test_without_an_end_phrase_a_random_phrase_ends_nothing():
    h = await started()
    await h.say(END)
    assert h.ride.state is RideState.RIDING

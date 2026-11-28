"""The setup-screen endpoints, with a fake speech service (no network, no credits), plus a few checks
against the REAL speech service with no key at all, to prove nothing crashes without keys."""

import base64

import pytest
from fastapi.testclient import TestClient

from app import config
from app.alerts import MockAlerts
from app.main import app
from app.speech import BadKey, KeyNotSet, OutOfCredits, SpeechError, Transcript
from tests.test_ride import FakeSpeech, PLATE, SAFE, WAKE

SAFE_DEV = "अम्मा कल नीली साड़ी धुलवा देना"
WAKE_DEV = "चलो मीरा राइड शुरू करो"
KEYS = ("SARVAM_API_KEY", "WISPR_API_KEY", "TELEGRAM_BOT_TOKEN", "ALERTS_MODE")


@pytest.fixture
def api(monkeypatch):
    speech = FakeSpeech()
    monkeypatch.setattr(app.state, "speech", speech)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    monkeypatch.setattr(app.state, "rides", {})
    return TestClient(app), speech


@pytest.fixture
def no_key(monkeypatch):
    """The REAL speech service with no Sarvam key set anywhere."""
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app.state, "speech", None)
    monkeypatch.setattr(app.state, "alerts", MockAlerts())
    return TestClient(app)


def hear(speech, clip, text, lang="hi-IN"):
    speech.heard[clip] = Transcript(text, lang, 1.0)


def clips(field, prefix, n=3):
    return [(field, (f"{prefix}{i}.wav", f"{prefix}{i}".encode(), "audio/wav")) for i in range(1, n + 1)]


def record(speech, wake_texts, safe_texts):
    """The six clips of a setup: the fake service 'hears' the given texts."""
    for i, text in enumerate(wake_texts, 1):
        hear(speech, f"w{i}".encode(), text)
    for i, text in enumerate(safe_texts, 1):
        hear(speech, f"s{i}".encode(), text)
    return [*clips("wake", "w"), *clips("safe", "s")]


def three(text):
    return [text, text, text]


def error(response):
    return response.json()["detail"]


# --- /setup/enroll -------------------------------------------------------------------------
def test_enroll_returns_no_voiceprint_and_says_cloning_is_unavailable(api):
    client, speech = api
    response = client.post("/setup/enroll", files=clips("clips", "r"), data={"consent": "true"})
    assert response.status_code == 200
    assert response.json() == {"voiceprint": None, "voice_id": None, "cloning": "unavailable", "voice_sample": None,
                               "voice_check": "unavailable"}
    assert speech.transcribed == [] and speech.spoken == []  # nothing was sent to a speech service


@pytest.mark.parametrize("field", ["clips", "clips[]"])
def test_enroll_accepts_both_spellings_of_the_field_name(api, field):
    client, _ = api
    assert client.post("/setup/enroll", files=clips(field, "r"), data={"consent": "true"}).status_code == 200


@pytest.mark.parametrize("consent", ["true", "True", "1", "on", "yes"])
def test_enroll_accepts_the_usual_ways_of_saying_yes(api, consent):
    client, _ = api
    assert client.post("/setup/enroll", files=clips("clips", "r"), data={"consent": consent}).status_code == 200


@pytest.mark.parametrize("data", [{}, {"consent": "false"}, {"consent": ""}, {"consent": "maybe"}])
def test_enroll_needs_her_consent(api, data):
    client, _ = api
    response = client.post("/setup/enroll", files=clips("clips", "r"), data=data)
    assert response.status_code == 422 and error(response)["code"] == "consent_required"


@pytest.mark.parametrize("n", [0, 1, 2, 4])
def test_enroll_needs_exactly_three_clips(api, n):
    client, _ = api
    response = client.post("/setup/enroll", files=clips("clips", "r", n) or None, data={"consent": "true"})
    assert response.status_code == 422 and error(response)["code"] == "wrong_number_of_recordings"


def test_enroll_refuses_an_empty_or_overlong_clip(api):
    client, _ = api
    empty = [("clips", ("a.wav", b"", "audio/wav")), *clips("clips", "r", 2)]
    assert error(client.post("/setup/enroll", files=empty, data={"consent": "true"}))["code"] == "empty_recording"
    huge = [("clips", ("a.wav", b"x" * (config.MAX_STT_BYTES + 1), "audio/wav")), *clips("clips", "r", 2)]
    response = client.post("/setup/enroll", files=huge, data={"consent": "true"})
    assert response.status_code == 413 and error(response)["code"] == "recording_too_long"


def test_enroll_rejects_a_clip_that_is_not_a_file_and_a_body_that_is_not_a_form(api):
    client, _ = api
    response = client.post("/setup/enroll", data={"consent": "true", "clips": ["a", "b", "c"]})
    assert response.status_code == 422 and error(response)["code"] == "not_a_file"
    response = client.post("/setup/enroll", json={"consent": "true"})
    assert response.status_code == 422


def test_enroll_works_with_no_keys_because_it_needs_none(no_key):
    response = no_key.post("/setup/enroll", files=clips("clips", "r"), data={"consent": "true"})
    assert response.status_code == 200 and response.json()["cloning"] == "unavailable"


# --- /setup/phrases ---------------------------------------------------------------------------
def test_good_recordings_are_accepted_and_the_stored_phrases_come_back(api):
    client, speech = api
    files = record(speech, [WAKE, WAKE, "chalo mera ride shuru karo"], three(SAFE))
    response = client.post("/setup/phrases", files=files, data={"voiceprint": ""})
    assert response.status_code == 200
    assert response.json() == {"accepted": True, "wake_text": WAKE, "safe_text": SAFE, "end_text": None, "reason": None,
                                "field": None, "message": None}


def test_the_response_has_exactly_the_contract_fields(api):
    client, speech = api
    body = client.post("/setup/phrases", files=record(speech, three(WAKE), three(SAFE))).json()
    assert set(body) == {"accepted", "wake_text", "safe_text", "end_text", "reason", "field", "message"}


def test_devanagari_recordings_are_accepted(api):
    client, speech = api
    body = client.post("/setup/phrases", files=record(speech, three(WAKE_DEV), three(SAFE_DEV))).json()
    assert body["accepted"] and body["safe_text"] == SAFE_DEV


def test_every_clip_is_transcribed_once_and_nothing_else_is_called(api):
    client, speech = api
    client.post("/setup/phrases", files=record(speech, three(WAKE), three(SAFE)))
    assert sorted(speech.transcribed) == sorted([b"w1", b"w2", b"w3", b"s1", b"s2", b"s3"])
    assert speech.translations == [] and speech.spoken == []


@pytest.mark.parametrize("wake_field, safe_field", [("wake[]", "safe[]"), ("wake", "safe[]"), ("wake[]", "safe")])
def test_phrases_accepts_both_spellings_of_the_field_names(api, wake_field, safe_field):
    client, speech = api
    record(speech, three(WAKE), three(SAFE))
    files = [*clips(wake_field, "w"), *clips(safe_field, "s")]
    assert client.post("/setup/phrases", files=files).json()["accepted"]


@pytest.mark.parametrize(
    "wake, safe, reason",
    [
        (three("chalo meera"), three(SAFE), "too_short"),
        (three(WAKE), three("amma ok"), "too_short"),
        ([WAKE, "amma kal neeli saree", "turn left at the temple"], three(SAFE), "not_consistent"),
        (three(WAKE), three(WAKE), "too_similar"),
        (three("amma kal neeli saree"), three(SAFE), "too_similar"),
        (three("hera help me please"), three(SAFE), "too_similar"),
        (three(WAKE), three("amma main dus minute mein pahunch jaungi"), "too_similar"),  # everyday speech
    ],
)
def test_a_rejected_phrase_is_a_normal_200_with_a_reason(api, wake, safe, reason):
    client, speech = api
    response = client.post("/setup/phrases", files=record(speech, wake, safe))
    assert response.status_code == 200
    body = response.json()
    assert (body["accepted"], body["reason"]) == (False, reason)
    assert body["wake_text"] is None and body["safe_text"] is None


def test_one_silent_clip_is_tolerated(api):
    client, speech = api
    body = client.post("/setup/phrases", files=record(speech, [WAKE, "", WAKE], three(SAFE))).json()
    assert body["accepted"] is True


def test_two_silent_clips_make_the_recordings_inconsistent_and_the_answer_says_which_phrase(api):
    client, speech = api
    body = client.post("/setup/phrases", files=record(speech, ["", "", WAKE], three(SAFE))).json()
    assert (body["accepted"], body["reason"], body["field"]) == (False, "not_consistent", "wake")
    assert "wake phrase" in body["message"] and WAKE not in body["message"]


# --- the numbers-only log that explains a rejected phrase (never the words) ---------------------
def tone(seconds, level):
    import numpy as np

    from app.audio import write_wav

    t = np.linspace(0, seconds, int(16000 * seconds), endpoint=False)
    return write_wav((level * np.sin(2 * np.pi * 220 * t)).astype("float32"))


def test_the_take_log_has_the_numbers_but_never_the_words(api, caplog):
    import logging

    client, speech = api
    takes = {"wake": [tone(2.0, 0.30), tone(2.1, 0.31), tone(2.2, 0.32)],
             "safe": [tone(3.0, 0.50), tone(3.1, 0.51), tone(3.2, 0.52)]}
    words = {"wake": SAFE_DEV.replace("अम्मा", "मीरा"), "safe": SAFE_DEV}
    files = []
    for name, clips_ in takes.items():
        for n, wav in enumerate(clips_):
            hear(speech, wav, words[name])
            files.append((name, (f"{name}{n}.wav", wav, "audio/wav")))
    with caplog.at_level(logging.INFO, logger="hera.setup"):
        response = client.post("/setup/phrases", files=files)
    assert response.status_code == 200
    text = " ".join(r.getMessage() for r in caplog.records if r.name == "hera.setup")
    assert "setup wake takes" in text and "setup safe takes" in text
    assert "2.0s" in text and "peak 0.3" in text and "agreement [100, 100, 100]" in text
    for secret in (SAFE_DEV, words["wake"], "नीली", "साड़ी"):
        assert secret not in text


def test_a_clip_that_cannot_be_measured_never_breaks_setup(api, caplog):
    import logging

    client, speech = api
    with caplog.at_level(logging.INFO, logger="hera.setup"):
        response = client.post("/setup/phrases", files=record(speech, three(WAKE_DEV), three(SAFE_DEV)))
    assert response.status_code == 200 and response.json()["accepted"] is True
    assert any("could not be measured" in r.getMessage() for r in caplog.records)



@pytest.mark.parametrize("n_wake, n_safe", [(2, 3), (3, 2), (4, 3), (0, 3), (3, 0)])
def test_the_wrong_number_of_recordings_is_a_bad_request(api, n_wake, n_safe):
    client, speech = api
    record(speech, three(WAKE), three(SAFE))
    files = [*clips("wake", "w", n_wake), *clips("safe", "s", n_safe)]
    response = client.post("/setup/phrases", files=files or None)
    assert response.status_code == 422 and error(response)["code"] == "wrong_number_of_recordings"


def test_an_empty_recording_is_a_bad_request(api):
    client, speech = api
    files = record(speech, three(WAKE), three(SAFE))
    files[1] = ("wake", ("w2.wav", b"", "audio/wav"))
    assert error(client.post("/setup/phrases", files=files))["code"] == "empty_recording"


def test_the_voiceprint_field_is_accepted_and_ignored(api):
    client, speech = api
    files = record(speech, three(WAKE), three(SAFE))
    response = client.post("/setup/phrases", files=files, data={"voiceprint": "c29tZS1iYXNlNjQ="})
    assert response.json()["accepted"]


@pytest.mark.parametrize(
    "failure, status, code",
    [
        (KeyNotSet(), 503, "key_not_set"),
        (BadKey(), 502, "bad_key"),
        (OutOfCredits(), 503, "out_of_credits"),
        (SpeechError("timeout", "/speech-to-text"), 504, "timeout"),
        (SpeechError("rate_limited"), 503, "rate_limited"),
        (SpeechError("provider_error", "HTTP 400"), 502, "provider_error"),
        (SpeechError("audio_too_long"), 413, "audio_too_long"),
    ],
)
def test_speech_problems_become_clear_http_errors(api, failure, status, code):
    client, speech = api
    files = record(speech, three(WAKE), three(SAFE))
    speech.fail_transcribe = failure
    response = client.post("/setup/phrases", files=files)
    assert response.status_code == status
    assert error(response)["code"] == code and error(response)["message"]


def test_with_no_key_at_all_phrases_answers_key_not_set_instead_of_crashing(no_key):
    response = no_key.post("/setup/phrases", files=[*clips("wake", "w"), *clips("safe", "s")])
    assert response.status_code == 503
    assert error(response) == {"code": "key_not_set", "message": "SARVAM_API_KEY is not set"}


# --- /wake/check -----------------------------------------------------------------------------------
def clip_json(speech, text, lang="hi-IN", wake=WAKE, voiceprint=None, name=b"clip"):
    hear(speech, name, text, lang)
    return {"audio_b64": base64.b64encode(name).decode(), "wake_text": wake, "voiceprint": voiceprint}


def test_her_wake_phrase_is_a_match(api):
    client, speech = api
    body = client.post("/wake/check", json=clip_json(speech, WAKE)).json()
    assert body == {"matched": True, "similarity": None, "text_score": 100}  # her voice is not checked yet


def test_the_wake_phrase_inside_a_longer_sentence_still_matches(api):
    client, speech = api
    assert client.post("/wake/check", json=clip_json(speech, "arre chalo meera ride shuru karo bhaiya")).json()["matched"]


@pytest.mark.parametrize(
    "heard, matched, score",
    [
        ("chalo meera ride shuru", True, 80),  # 4 of 5 words
        ("chalo meera ride", False, 60),  # 3 of 5
        ("turn left at the temple", False, 0),
        ("ride shuru karo", False, 60),
        ("", False, 0),
    ],
)
def test_partial_and_wrong_phrases(api, heard, matched, score):
    client, speech = api
    body = client.post("/wake/check", json=clip_json(speech, heard)).json()
    assert (body["matched"], body["text_score"]) == (matched, score)


def test_the_phrase_matches_across_scripts(api):
    client, speech = api
    assert client.post("/wake/check", json=clip_json(speech, WAKE_DEV)).json()["matched"]
    assert client.post("/wake/check", json=clip_json(speech, WAKE, wake=WAKE_DEV)).json()["matched"]


def test_the_driver_saying_the_words_does_not_wake_hera_but_the_score_is_still_reported(api):
    client, speech = api
    body = client.post("/wake/check", json=clip_json(speech, WAKE, lang="kn-IN")).json()
    assert body["matched"] is False and body["text_score"] == 100


def test_the_voiceprint_is_accepted_and_ignored_for_now(api):
    client, speech = api
    body = client.post("/wake/check", json=clip_json(speech, WAKE, voiceprint="c29tZQ==")).json()
    assert body["matched"] and body["similarity"] is None


def test_wake_check_refuses_bad_input(api):
    client, speech = api
    good = clip_json(speech, WAKE)
    assert error(client.post("/wake/check", json={**good, "audio_b64": "not base64!!"}))["code"] == "bad_audio"
    assert error(client.post("/wake/check", json={**good, "audio_b64": ""}))["code"] == "empty_recording"
    assert error(client.post("/wake/check", json={**good, "wake_text": "chalo meera"}))["code"] == "wake_text_too_short"
    too_long = base64.b64encode(b"x" * (config.MAX_STT_BYTES + 1)).decode()
    response = client.post("/wake/check", json={**good, "audio_b64": too_long})
    assert response.status_code == 413
    assert client.post("/wake/check", json={"wake_text": WAKE}).status_code == 422  # a missing field
    assert speech.transcribed == []  # bad input never reaches the speech service


@pytest.mark.parametrize("failure, status", [(KeyNotSet(), 503), (BadKey(), 502), (SpeechError("timeout"), 504)])
def test_wake_check_turns_speech_problems_into_clear_errors(api, failure, status):
    client, speech = api
    payload = clip_json(speech, WAKE)
    speech.fail_transcribe = failure
    response = client.post("/wake/check", json=payload)
    assert response.status_code == status and error(response)["code"] == failure.code


def test_with_no_key_at_all_wake_check_answers_key_not_set(no_key):
    payload = {"audio_b64": base64.b64encode(b"some audio").decode(), "wake_text": WAKE, "voiceprint": None}
    response = no_key.post("/wake/check", json=payload)
    assert response.status_code == 503 and error(response)["code"] == "key_not_set"


# --- the whole setup, then a ride, using what setup returned -------------------------------------------
def test_what_setup_returns_is_what_the_ride_and_the_wake_check_use(api):
    client, speech = api
    enrol = client.post("/setup/enroll", files=clips("clips", "r"), data={"consent": "true"}).json()
    phrases = client.post("/setup/phrases", files=record(speech, three(WAKE_DEV), three(SAFE_DEV))).json()
    assert enrol["cloning"] == "unavailable" and phrases["accepted"]

    # the browser keeps the two texts; later speech in English letters still wakes Hera
    wake = clip_json(speech, WAKE, wake=phrases["wake_text"], voiceprint=enrol["voiceprint"], name=b"later")
    assert client.post("/wake/check", json=wake).json()["matched"]

    ride = client.post("/ride/start", json={
        "language": "hi-IN", "contacts": [{"label": "Mom"}], "wake_text": phrases["wake_text"],
        "safe_text": phrases["safe_text"], "plate": PLATE, "origin": {"lat": 12.9352, "lng": 77.6245},
        "voiceprint": enrol["voiceprint"], "voice_id": enrol["voice_id"],
    })
    assert ride.status_code == 200 and ride.json()["ride_id"].startswith("r_")

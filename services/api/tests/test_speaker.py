"""Speaker verification with a fake model: decoding, calibration, the voiceprint, loading in the background,
the time limit and the fallback, and the judge the ride uses."""

import asyncio
import base64
import json
import threading
import time

import numpy as np
import pytest

from app import config
from app.models import UtteranceEvent
from app.ride import LanguageRoutingJudge, VoiceResult
from app.speaker import (
    BadVoiceprint,
    ClipTooShort,
    SpeakerAudioError,
    SpeakerService,
    SpeakerUnavailable,
    SpeakerVoiceJudge,
    VoiceUnreliable,
    build_voiceprint,
    calibrate,
    cosine,
    decode_voiceprint,
    decode_wav,
    encode_voiceprint,
    load_reference_voices,
    unit,
)
from app.speech import Transcript
from tests.speaker_fakes import (
    MODEL_NAME,
    FakeModel,
    StubService,
    features,
    loaded_service,
    make_audio,
    make_wav,
    reference_vectors,
    voiceprint_for,
)
from tests.test_ride import SAFE, Harness, trigger_sos, types

HI, KN = "hi-IN", "kn-IN"


def reading(voice, n=3, seconds=4.0, seed0=10):
    return [make_wav(voice, seconds, seed=seed0 + i) for i in range(n)]


def heard(language):
    return Transcript("kuch bhi", language, 1.0)


# --- audio ---------------------------------------------------------------------------------------
def test_decoding_a_wav_gives_16k_mono_floats():
    audio = decode_wav(make_wav(2, 2.0))
    assert audio.dtype == np.float32 and audio.ndim == 1 and len(audio) == 2 * 16000


def test_stereo_is_mixed_down_and_other_sample_rates_are_converted():
    assert decode_wav(make_wav(2, 2.0, channels=2)).ndim == 1
    eight_k = decode_wav(make_wav(2, 2.0, rate=8000))
    assert abs(len(eight_k) - 2 * 16000) <= 1


@pytest.mark.parametrize("junk", [b"", b"not audio at all", b"x" * 5000])
def test_unreadable_audio_is_an_audio_error(junk):
    with pytest.raises(SpeakerAudioError):
        decode_wav(junk)


# --- calibration ------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw, expected", [(0.1, 0.0), (0.8, 1.0), (0.45, 0.5), (0.0, 0.0), (-0.4, 0.0), (0.95, 1.0), (0.275, 0.25)]
)
def test_calibration_maps_the_impostor_level_to_0_and_her_own_level_to_1(raw, expected):
    assert calibrate(raw, genuine=0.8, impostor=0.1) == pytest.approx(expected)


# --- the voiceprint -------------------------------------------------------------------------------------
def test_a_voiceprint_survives_the_trip_through_text():
    vp = voiceprint_for()
    back = decode_voiceprint(encode_voiceprint(vp))
    assert (back.model, back.references) == (vp.model, vp.references)
    assert back.genuine == pytest.approx(0.8) and back.impostor == pytest.approx(0.1)
    assert cosine(back.embedding, vp.embedding) == pytest.approx(1.0, abs=1e-5)


def good_payload(**changes):
    vp = voiceprint_for()
    payload = json.loads(base64.b64decode(encode_voiceprint(vp)))
    payload.update(changes)
    return payload


def encode_payload(payload) -> str:
    return base64.b64encode(json.dumps(payload).encode()).decode()


@pytest.mark.parametrize(
    "bad",
    [
        "", "!!!not base64!!!", "e30=",  # empty / not base64 / "{}"
        encode_payload(good_payload(v=2)),  # another version
        encode_payload({k: v for k, v in good_payload().items() if k != "e"}),  # a missing field
        encode_payload(good_payload(e="AAAA")),  # a vector that is too short
        encode_payload(good_payload(g=0.1, i=0.8)),  # her own level below the others'
        encode_payload(good_payload(g=3.0)),  # impossible
        encode_payload(good_payload(g="high")),
        "A" * 20_000,  # far too large
    ],
)
def test_a_bad_voiceprint_is_refused(bad):
    with pytest.raises(BadVoiceprint):
        decode_voiceprint(bad)


def test_a_voiceprint_with_a_nan_is_refused():
    vector = np.full(8, np.nan, dtype="<f4")
    with pytest.raises(BadVoiceprint):
        decode_voiceprint(encode_payload(good_payload(e=base64.b64encode(vector.tobytes()).decode())))


def test_building_a_voiceprint_measures_her_against_herself_and_against_others():
    clips = [features(make_audio(0, 4.0, seed=s)) for s in (1, 2, 3)]
    vp = build_voiceprint(MODEL_NAME, clips, reference_vectors())
    assert 0.9 < vp.genuine <= 1.0  # her clips match each other
    assert vp.impostor < 0.2  # the other voices do not match her
    assert vp.references == 5
    assert vp.genuine - vp.impostor > 0.7


def test_each_clip_is_scored_against_the_others_never_against_itself():
    a, b = features(make_audio(0, 4.0, seed=1)), features(make_audio(0, 4.0, seed=2))
    identical = build_voiceprint(MODEL_NAME, [a, a, a], reference_vectors())
    assert identical.genuine == pytest.approx(1.0, abs=1e-4)
    different = build_voiceprint(MODEL_NAME, [a, b, features(make_audio(0, 4.0, seed=3))], reference_vectors())
    assert different.genuine < identical.genuine  # real clips differ a little: a clip is not compared with itself


def test_without_reference_voices_a_default_is_used_and_marked():
    clips = [features(make_audio(0, 4.0, seed=s)) for s in (1, 2, 3)]
    vp = build_voiceprint(MODEL_NAME, clips, [])
    assert vp.impostor == config.SPEAKER_DEFAULT_IMPOSTOR and vp.references == 0


def test_three_clips_from_different_people_make_no_voiceprint():
    clips = [features(make_audio(v, 4.0, seed=1)) for v in (0, 1, 2)]
    with pytest.raises(VoiceUnreliable, match="same voice"):
        build_voiceprint(MODEL_NAME, clips, reference_vectors())


def test_a_voice_that_does_not_stand_apart_from_others_makes_no_voiceprint():
    clips = [features(make_audio(0, 4.0, seed=s)) for s in (1, 2, 3)]
    lookalikes = [features(make_audio(0, 4.0, seed=s)) for s in (7, 8, 9, 10)]  # references that sound just like her
    with pytest.raises(VoiceUnreliable, match="stand apart"):
        build_voiceprint(MODEL_NAME, clips, lookalikes)


# --- reference voices file --------------------------------------------------------------------------------
def write_references(path, model=MODEL_NAME, vectors=None, extra=None):
    vectors = vectors if vectors is not None else reference_vectors()
    voices = [{"id": f"v{i}", "kind": "tts", "emb": base64.b64encode(np.asarray(v, "<f4").tobytes()).decode()}
              for i, v in enumerate(vectors)] + (extra or [])
    path.write_text(json.dumps({"model": model, "voices": voices}), encoding="utf-8")


def test_reference_voices_load_from_a_file(tmp_path):
    write_references(tmp_path / "r.json")
    loaded = load_reference_voices(tmp_path / "r.json")
    assert len(loaded) == 5 and np.allclose(loaded[0], reference_vectors()[0])


def test_a_missing_corrupt_or_mismatched_reference_file_means_no_references(tmp_path):
    assert load_reference_voices(tmp_path / "missing.json") == []
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert load_reference_voices(tmp_path / "bad.json") == []
    write_references(tmp_path / "other.json", model="some-other-model")
    assert load_reference_voices(tmp_path / "other.json") == []
    (tmp_path / "shape.json").write_text(json.dumps({"model": MODEL_NAME, "voices": [{"nope": 1}]}), encoding="utf-8")
    assert load_reference_voices(tmp_path / "shape.json") == []


def test_unusable_vectors_in_the_reference_file_are_skipped(tmp_path):
    nan = {"id": "n", "kind": "tts", "emb": base64.b64encode(np.full(192, np.nan, "<f4").tobytes()).decode()}
    tiny = {"id": "t", "kind": "tts", "emb": base64.b64encode(np.ones(3, "<f4").tobytes()).decode()}
    write_references(tmp_path / "r.json", extra=[nan, tiny])
    assert len(load_reference_voices(tmp_path / "r.json")) == 5


# --- loading in the background ---------------------------------------------------------------------------------
async def test_loading_succeeds_and_health_says_loaded():
    service = SpeakerService(loader=lambda: FakeModel(), mode="auto")
    assert service.health_state == "fallback" and service.status == "not_started"
    await service.load()
    assert (service.status, service.health_state, service.is_loaded) == ("loaded", "loaded", True)
    assert service.model_name == MODEL_NAME


@pytest.mark.parametrize(
    "failure", [ImportError("No module named 'torch'"), OSError("no network"), RuntimeError("bad checkpoint")]
)
async def test_any_failure_to_load_means_fallback_and_never_raises(failure):
    def loader():
        raise failure

    service = SpeakerService(loader=loader, mode="auto")
    await service.load()
    assert (service.status, service.health_state, service.is_loaded) == ("fallback", "fallback", False)
    assert type(failure).__name__ in service.error


async def test_loading_does_not_block_the_app_and_health_stays_fallback_until_it_is_done():
    gate = threading.Event()

    def slow_loader():
        gate.wait(5)
        return FakeModel()

    service = SpeakerService(loader=slow_loader, mode="auto")
    task = asyncio.create_task(service.load())
    await asyncio.sleep(0.05)
    ticks = 0
    while ticks < 20:  # the event loop is free to do other work while the model loads
        await asyncio.sleep(0.001)
        ticks += 1
    assert service.status == "loading" and service.health_state == "fallback"
    gate.set()
    await task
    assert service.health_state == "loaded"


async def test_the_off_mode_never_calls_the_loader():
    called = []
    service = SpeakerService(loader=lambda: called.append(1) or FakeModel(), mode="off")
    await service.load()
    assert called == [] and service.status == "off" and service.health_state == "fallback"


async def test_loading_twice_loads_once():
    calls = []
    service = SpeakerService(loader=lambda: calls.append(1) or FakeModel(), mode="auto")
    await asyncio.gather(service.load(), service.load())
    await service.load()
    assert len(calls) == 1


def test_the_service_is_built_from_settings(monkeypatch):
    monkeypatch.setenv("SPEAKER_VERIFICATION", "off")
    assert SpeakerService.from_settings(config.load_settings()).status == "off"
    monkeypatch.setenv("SPEAKER_VERIFICATION", "auto")
    assert SpeakerService.from_settings(config.load_settings()).status == "not_started"
    monkeypatch.setenv("SPEAKER_VERIFICATION", "nonsense")
    assert config.load_settings().speaker_mode == "auto"


# --- the time limit and the fallback ------------------------------------------------------------------------------
async def test_nothing_can_be_embedded_before_the_model_is_loaded():
    service = SpeakerService(loader=lambda: FakeModel(), mode="auto")
    with pytest.raises(SpeakerUnavailable, match="not loaded"):
        await service.embed(make_wav(0))


async def test_a_clip_too_short_to_judge_falls_back():
    service = await loaded_service()
    with pytest.raises(SpeakerUnavailable, match="too short"):
        await service.embed(make_wav(0, seconds=0.2))


async def test_a_slow_model_is_given_up_on_after_the_time_limit():
    model = FakeModel(delay=0.4)
    service = await loaded_service(model)
    began = time.perf_counter()
    with pytest.raises(SpeakerUnavailable, match="too long"):
        await service.embed(make_wav(0), timeout=0.05)
    assert time.perf_counter() - began < 0.3  # we did not wait for the model
    await asyncio.sleep(0.6)  # the abandoned work finishes quietly
    assert service._inflight == 0


async def test_a_model_that_fails_or_returns_rubbish_falls_back_for_that_call():
    for model in (FakeModel(error=RuntimeError("boom")), FakeModel(vector=np.full(192, np.nan, "float32")),
                  FakeModel(vector=np.ones(2, "float32"))):
        service = await loaded_service(model)
        with pytest.raises(SpeakerUnavailable):
            await service.embed(make_wav(0))


async def test_when_the_model_is_swamped_new_calls_fall_back_instead_of_queueing():
    service = await loaded_service(FakeModel(delay=0.5))
    started = [asyncio.create_task(service.embed(make_wav(0), timeout=0.05)) for _ in range(config.SPEAKER_MAX_INFLIGHT)]
    await asyncio.sleep(0.01)
    with pytest.raises(SpeakerUnavailable, match="busy"):
        await service.embed(make_wav(0), timeout=0.05)
    results = await asyncio.gather(*started, return_exceptions=True)
    assert all(isinstance(r, SpeakerUnavailable) for r in results)
    await asyncio.sleep(1.8)  # let the stuck work drain
    assert service._inflight == 0


# --- enrolment and scoring ----------------------------------------------------------------------------------------------
async def test_enrolling_three_clips_gives_a_calibrated_voiceprint():
    service = await loaded_service()
    vp = await service.enroll(reading(0))
    assert vp.model == MODEL_NAME and vp.references == 5 and vp.genuine > 0.9 and vp.impostor < 0.2


async def test_enrolment_refuses_clips_that_are_too_short_unreadable_or_from_different_people():
    service = await loaded_service()
    with pytest.raises(ClipTooShort):
        await service.enroll([make_wav(0, 1.0)] * 3)
    with pytest.raises(SpeakerAudioError):
        await service.enroll([b"garbage"] * 3)
    with pytest.raises(VoiceUnreliable):
        await service.enroll([make_wav(0, 4.0), make_wav(1, 4.0), make_wav(2, 4.0)])


async def test_enrolment_without_a_loaded_model_is_unavailable():
    service = SpeakerService(loader=lambda: FakeModel(), mode="auto")
    with pytest.raises(SpeakerUnavailable):
        await service.enroll(reading(0))


async def test_her_voice_scores_high_and_other_voices_score_near_zero():
    service = await loaded_service()
    vp = await service.enroll(reading(0))
    hers = [await service.score(vp, make_wav(0, s, seed=50 + s)) for s in (1, 2, 3, 6)]
    others = [await service.score(vp, make_wav(v, 3.0, seed=50)) for v in (1, 2, 3, 4)]
    assert min(hers) > 0.9 and max(others) < 0.1


async def test_a_voiceprint_from_another_model_is_refused():
    service = await loaded_service()
    with pytest.raises(BadVoiceprint, match="different model"):
        await service.score(voiceprint_for(model="another-model"), make_wav(0))


# --- the judge the ride uses ---------------------------------------------------------------------------------------------
async def judge_with(score, language=HI, **stub):
    judge = SpeakerVoiceJudge(StubService(score, **stub), voiceprint_for())
    return await judge.judge(b"audio", heard(language))


@pytest.mark.parametrize("score", [0.75, 0.8, 0.95, 1.0])
async def test_a_high_score_is_her_whatever_the_language(score):
    for language in (HI, KN, "ta-IN"):
        assert await judge_with(score, language) == VoiceResult("you", score)


@pytest.mark.parametrize("score", [0.0, 0.3, 0.59])
async def test_a_low_score_is_not_her_so_the_driver_whatever_the_language(score):
    for language in (HI, KN):
        assert await judge_with(score, language) == VoiceResult("driver", score)


@pytest.mark.parametrize("score", [0.6, 0.65, 0.74])
async def test_in_the_unclear_band_the_language_decides_and_the_score_is_kept(score):
    assert await judge_with(score, HI) == VoiceResult("you", score)
    assert await judge_with(score, "en-IN") == VoiceResult("you", score)
    assert await judge_with(score, KN) == VoiceResult("driver", score)
    assert await judge_with(score, "ta-IN") == VoiceResult("unknown", score)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"loaded": False},
        {"error": SpeakerUnavailable("too slow")},
        {"error": SpeakerAudioError("junk")},
        {"error": BadVoiceprint("old")},
    ],
)
async def test_whenever_the_voice_cannot_be_checked_the_language_decides_automatically(kwargs):
    assert await judge_with(0.1, HI, **kwargs) == VoiceResult("you", None)
    assert await judge_with(0.9, KN, **kwargs) == VoiceResult("driver", None)
    assert await judge_with(0.9, "ta-IN", **kwargs) == VoiceResult("unknown", None)


async def test_without_a_voiceprint_it_is_language_routing():
    judge = SpeakerVoiceJudge(StubService(0.99), None)
    assert await judge.judge(b"x", heard(HI)) == VoiceResult("you", None)
    assert await judge.judge(b"x", heard(KN)) == VoiceResult("driver", None)


async def test_the_judge_with_a_real_service_and_real_audio():
    service = await loaded_service()
    vp = await service.enroll(reading(0))
    judge = SpeakerVoiceJudge(service, vp)
    assert (await judge.judge(make_wav(0, 2.0, seed=77), heard(HI))).speaker == "you"
    other = await judge.judge(make_wav(3, 2.0, seed=77), heard(HI))
    assert other.speaker == "driver" and other.similarity < 0.1
    assert (await judge.judge(make_wav(0, 0.2), heard(HI))) == VoiceResult("you", None)  # too short: language


# --- the ride, with her real voice being checked -------------------------------------------------------------------------------
def voice_ride(score):
    return Harness(voice=SpeakerVoiceJudge(StubService(score), voiceprint_for()))


async def test_a_stressed_voice_still_sets_off_the_alarm_but_cannot_wake_or_cancel():
    h = voice_ride(0.65)  # in the unclear band: Hindi, so it counts as her, but not strongly
    assert [e["state"] for e in await trigger_sos(h) if e["type"] == "sos_state"] == ["alerting", "countdown"]
    assert await h.say("Hera cancel") == []  # 0.65 is below the 0.8 needed to cancel
    idle = voice_ride(0.65)
    assert await idle.say("chalo meera ride shuru karo") == []  # and below the 0.75 needed to wake Hera


async def test_a_voice_that_is_not_hers_can_do_nothing_privileged_even_in_her_language():
    h = voice_ride(0.2)
    await h.ride.start()
    assert await trigger_sos(h) == []  # the alarm is for her voice only
    assert h.alerts.records == []
    assert await h.say("chalo meera ride khatam") == [] and h.ride.state.value == "riding"


async def test_her_clear_voice_can_do_everything():
    h = voice_ride(0.9)
    assert await h.say("chalo meera ride shuru karo")  # wakes Hera: the announcement
    await trigger_sos(h)
    assert [e["state"] for e in await h.say("Hera cancel") if e["type"] == "sos_state"] == ["cancelled"]


async def test_when_the_voice_check_breaks_mid_ride_the_ride_carries_on_by_language():
    judge = SpeakerVoiceJudge(StubService(0.9, error=SpeakerUnavailable("too slow")), voiceprint_for())
    h = Harness(voice=judge)
    await h.ride.start()
    events = await h.say("ye raasta accha hai")  # Hindi, so hers by language
    assert types(events)[0] == "transcript" and events[0]["speaker"] == "you"
    assert [e["state"] for e in await trigger_sos(h) if e["type"] == "sos_state"] == ["alerting", "countdown"]

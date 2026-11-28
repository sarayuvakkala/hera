"""Voice cloning units: her reference clips and the Sarvam call with its 3-second fallback. Sarvam is a fake HTTP
transport. (The ride and API parts are in test_cloning_ride.py.)"""

import asyncio
import base64
import dataclasses

import httpx
import numpy as np
import pytest

from app import config
from app.audio import read_wav, write_wav
from app.cloning import check_reference, reference_from_clips, trim_silence
from app.speech import Audio, SarvamClient, SpeechError, SpeechService, Translation


def make_audio(voice: int, seconds: float, seed: int = 0) -> np.ndarray:
    """A steady tone with overtones and a little noise: stands in for a voice."""
    rng = np.random.default_rng(seed * 1000 + voice)
    t = np.arange(int(seconds * 16000)) / 16000
    f0 = 170 + 97 * voice
    tone = sum(np.sin(2 * np.pi * f0 * k * t + voice) / k for k in (1, 2, 3, 5))
    return (0.2 * tone + 0.01 * rng.standard_normal(len(t))).astype("float32")


def make_wav(voice: int, seconds: float, seed: int = 0) -> bytes:
    return write_wav(make_audio(voice, seconds, seed))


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


# --- reference clips ---------------------------------------------------------------------------------------------
def test_silence_is_trimmed_from_both_ends():
    audio = make_audio(0, 2.0)
    padded = __import__("numpy").concatenate([__import__("numpy").zeros(16000, "float32"), audio, __import__("numpy").zeros(16000, "float32")])
    assert 1.8 * 16000 < len(trim_silence(padded)) < 2.3 * 16000


def test_a_quiet_or_empty_clip_trims_to_nothing():
    import numpy as np

    assert len(trim_silence(np.zeros(16000, "float32"))) == 0 and len(trim_silence(np.zeros(5, "float32"))) == 0


def test_her_three_clips_are_joined_into_one_reference():
    ref = reference_from_clips([make_wav(0, 4.0, seed=i) for i in range(3)])
    assert ref is not None and 10 < len(read_wav(ref)) / 16000 <= config.CLONE_MAX_REFERENCE_SECONDS


def test_a_long_reference_is_capped():
    ref = reference_from_clips([make_wav(0, 14.0, seed=i) for i in range(3)])
    assert len(read_wav(ref)) / 16000 <= config.CLONE_MAX_REFERENCE_SECONDS + 0.01


@pytest.mark.parametrize("clips", [[], [b"junk"], [make_wav(0, 1.0)], [make_wav(0, 1.2), make_wav(0, 1.2)]])
def test_unusable_clips_give_no_reference(clips):
    assert reference_from_clips(clips) is None


def test_a_bad_clip_among_good_ones_is_skipped():
    ref = reference_from_clips([b"junk", make_wav(0, 4.0), make_wav(0, 4.0)])
    assert ref is not None


def test_a_sample_that_comes_back_from_the_browser_is_rechecked():
    assert check_reference(HER_SAMPLE) is not None and check_reference(b"junk") is None and check_reference(make_wav(0, 1.0)) is None


# --- the Sarvam call ------------------------------------------------------------------------------------------------
def test_the_clone_call_is_a_multipart_form_with_the_reference_and_no_saved_voice():
    seen: list[httpx.Request] = []
    audio = run(service_with(clone_ok(seen)).speak_cloned(TRANSLATION, HER_SAMPLE))
    request = seen[0]
    assert request.url.path == "/voices/clone" and request.headers["api-subscription-key"] == "test-key"
    assert request.headers["content-type"].startswith("multipart/form-data")
    body = request.content
    assert b'name="ref_audio"' in body and HER_SAMPLE[:200] in body and "ನನಗೆ".encode() in body
    assert b"kn-IN" in body and b"voice_id" not in body
    assert audio == Audio(b"CLONED", "mp3", "cloned")


def test_nothing_is_saved_at_sarvam():
    seen: list[httpx.Request] = []
    run(service_with(clone_ok(seen)).speak_cloned(TRANSLATION, HER_SAMPLE))
    assert [r.url.path for r in seen] == ["/voices/clone"]  # never /voices/create


def test_cloned_audio_is_never_cached(tmp_path):
    from app.cache import FileCache

    service = SpeechService(SarvamClient("k", transport=httpx.MockTransport(clone_ok()), backoff=0), FileCache(tmp_path))
    run(service.speak_cloned(TRANSLATION, HER_SAMPLE))
    assert list(tmp_path.rglob("*.*")) == []


@pytest.mark.parametrize("status", [400, 402, 429, 500])
def test_any_clone_failure_falls_back_to_the_neutral_voice(status):
    def handler(request):
        if request.url.path == "/voices/clone":
            return httpx.Response(status, json={"error": {"message": "no"}})
        return httpx.Response(200, json={"audios": [base64.b64encode(b"NEUTRAL").decode()]})

    assert run(service_with(handler).speak_cloned(TRANSLATION, HER_SAMPLE)) == Audio(b"NEUTRAL", "mp3", "neutral")


def test_a_slow_clone_gives_up_at_the_time_limit_and_speaks_neutral():
    async def go():
        async def slow(request):
            if request.url.path == "/voices/clone":
                await asyncio.sleep(2)
            return httpx.Response(200, json={"audios": [base64.b64encode(b"NEUTRAL").decode()]})

        service = SpeechService(SarvamClient("k", transport=httpx.MockTransport(slow), backoff=0), cache=None)
        began = asyncio.get_event_loop().time()
        audio = await service.speak_cloned(TRANSLATION, HER_SAMPLE, timeout=0.2)
        return audio, asyncio.get_event_loop().time() - began

    audio, took = run(go())
    assert audio.voice == "neutral" and took < 1.0


def test_the_default_time_limit_is_the_one_in_the_prd():
    assert config.CLONE_TIMEOUT_SECONDS == 3


def test_text_over_the_clone_limit_is_spoken_neutral_without_calling_clone():
    seen: list[httpx.Request] = []
    long = dataclasses.replace(TRANSLATION, text="ಅ" * (config.MAX_CLONE_CHARS + 1))
    audio = run(service_with(clone_ok(seen)).speak_cloned(long, HER_SAMPLE))
    assert audio.voice == "neutral" and all(r.url.path != "/voices/clone" for r in seen)


def test_with_no_key_cloning_is_unavailable_and_the_error_is_the_usual_one():
    service = service_with(clone_ok(), key="")
    assert service.can_clone is False
    with pytest.raises(SpeechError) as error:
        run(service.speak_cloned(TRANSLATION, HER_SAMPLE))
    assert error.value.code == "key_not_set"


def test_the_clone_log_line_has_no_words_in_it(caplog):
    caplog.set_level("WARNING", logger="hera.speech")
    run(service_with(lambda r: httpx.Response(400, json={}) if r.url.path == "/voices/clone"
                     else httpx.Response(200, json={"audios": [base64.b64encode(b"N").decode()]})).speak_cloned(TRANSLATION, HER_SAMPLE))
    text = " ".join(r.getMessage() for r in caplog.records)
    assert "fell back" in text and TRANSLATION.text not in text and TRANSLATION.source_text not in text

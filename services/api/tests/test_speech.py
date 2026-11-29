"""Offline tests: Sarvam is replaced by a fake transport, so no credits are used."""

import asyncio
import base64

import httpx
import pytest

from app import config
from app.cache import FileCache
from app.speech import (
    BadKey,
    KeyNotSet,
    OutOfCredits,
    SarvamClient,
    SpeechError,
    SpeechService,
    clean_translation,
)

KEY = "test-key-123"


def run(coro):
    return asyncio.run(coro)


def client_with(handler, key=KEY):
    return SarvamClient(key, transport=httpx.MockTransport(handler), backoff=0)


def explode(request):
    raise AssertionError("the network must not be called here")


def test_no_key_raises_before_any_network_call():
    async def go():
        client = client_with(explode, key="")
        with pytest.raises(KeyNotSet):
            await client.translate("hello", "en-IN", "hi-IN")
        await client.aclose()

    run(go())


def test_transcribe_sends_key_model_and_parses_result():
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["key"] = request.headers.get("api-subscription-key")
        seen["body"] = request.content
        return httpx.Response(
            200, json={"transcript": "  बाएं मुड़िए  ", "language_code": "hi-IN", "language_probability": 0.98}
        )

    async def go():
        client = client_with(handler)
        result = await client.transcribe(b"RIFF....")
        await client.aclose()
        return result

    result = run(go())
    assert seen["path"] == "/speech-to-text"
    assert seen["key"] == KEY
    assert b"saaras:v4" in seen["body"]
    assert result.text == "बाएं मुड़िए"
    assert result.language == "hi-IN"
    assert result.probability == 0.98


def test_transcribe_sends_keyterms_as_a_json_list():
    seen = {}

    def handler(request):
        seen["body"] = request.content.decode("utf-8", "ignore")
        return httpx.Response(200, json={"transcript": "x", "language_code": "hi-IN"})

    async def go():
        service = SpeechService(client_with(handler))
        await service.transcribe(b"RIFF....", extra_terms=("इंदिरानगर",))
        await service.client.aclose()

    run(go())
    assert 'name="keyterms"' in seen["body"]
    assert "मीटर" in seen["body"]  # a default term
    assert "इंदिरानगर" in seen["body"]  # the per-ride term


def test_transcribe_rejects_audio_over_thirty_seconds():
    async def go():
        client = client_with(explode)
        with pytest.raises(SpeechError) as info:
            await client.transcribe(b"x" * (config.MAX_STT_BYTES + 1))
        await client.aclose()
        return info.value.code

    assert run(go()) == "audio_too_long"


def test_translate_keeps_digits_and_strips_wrapping_quotes():
    seen = {}

    def handler(request):
        seen["json"] = request.read()
        return httpx.Response(200, json={"translated_text": '"ಇಲ್ಲಿ ನಿಲ್ಲಿ, ನಾನು ಇಳಿಯಬೇಕು!"'})

    async def go():
        client = client_with(handler)
        out = await client.translate("rukiye", "hi-IN", "kn-IN")
        await client.aclose()
        return out

    assert run(go()) == "ಇಲ್ಲಿ ನಿಲ್ಲಿ, ನಾನು ಇಳಿಯಬೇಕು!"
    assert b'"numerals_format":"international"' in seen["json"].replace(b" ", b"")
    assert config.TRANSLATE_MODEL.encode() in seen["json"]


def test_synthesize_decodes_audio():
    audio = b"fake-mp3-bytes"

    def handler(request):
        return httpx.Response(200, json={"audios": [base64.b64encode(audio).decode()]})

    async def go():
        client = client_with(handler)
        out = await client.synthesize("नमस्ते", "hi-IN", speaker="simran_hi_assistant")
        await client.aclose()
        return out

    assert run(go()) == audio


@pytest.mark.parametrize(
    "status, error",
    [(401, BadKey), (403, BadKey), (402, OutOfCredits)],
)
def test_account_problems_get_clear_errors(status, error):
    async def go():
        client = client_with(lambda request: httpx.Response(status, json={"error": "x"}))
        with pytest.raises(error):
            await client.translate("hello", "en-IN", "hi-IN")
        await client.aclose()

    run(go())


def test_provider_errors_never_leak_the_key():
    async def go():
        client = client_with(lambda request: httpx.Response(400, text="bad language_code"))
        with pytest.raises(SpeechError) as info:
            await client.translate("hello", "en-IN", "hi-IN")
        await client.aclose()
        return str(info.value)

    message = run(go())
    assert "provider_error" in message
    assert KEY not in message


def test_retries_a_busy_server_then_succeeds():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, text="busy")
        return httpx.Response(200, json={"translated_text": "ok"})

    async def go():
        client = client_with(handler)
        out = await client.translate("hello", "en-IN", "hi-IN")
        await client.aclose()
        return out

    assert run(go()) == "ok"
    assert calls["n"] == 3


def test_gives_up_with_rate_limited_after_retries():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(429, text="slow down")

    async def go():
        client = client_with(handler)
        with pytest.raises(SpeechError) as info:
            await client.translate("hello", "en-IN", "hi-IN")
        await client.aclose()
        return info.value.code

    assert run(go()) == "rate_limited"
    assert calls["n"] == 3  # first try + 2 retries


def test_clean_translation_only_strips_a_matching_wrapping_pair():
    assert clean_translation('  "abc"  ') == "abc"
    assert clean_translation("“abc”") == "abc"
    assert clean_translation('He said "go" now') == 'He said "go" now'
    assert clean_translation("abc") == "abc"


def test_service_uses_fixed_kannada_without_calling_the_network(tmp_path):
    async def go():
        service = SpeechService(client_with(explode), FileCache(tmp_path))
        out = await service.translate("यहाँ रोक दीजिए, मुझे उतरना है", "hi-IN", "kn-IN")
        await service.client.aclose()
        return out

    out = run(go())
    assert out.kind == "fixed"
    assert out.phrase_key == "get_off"
    assert out.text == "ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ, ನಾನು ಇಳಿಯಬೇಕು."
    assert out.verified is False


def test_service_falls_back_to_machine_translation(tmp_path):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(200, json={"translated_text": "ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು"})

    async def go():
        service = SpeechService(client_with(handler), FileCache(tmp_path))
        out = await service.translate("इंदिरानगर मेट्रो जाना है", "hi-IN", "kn-IN")
        await service.client.aclose()
        return out

    out = run(go())
    assert out.kind == "machine"
    assert out.phrase_key is None
    assert calls["n"] == 1


def test_service_passes_through_same_language_and_empty_text():
    async def go():
        service = SpeechService(client_with(explode))
        a = await service.translate("नमस्ते", "hi-IN", "hi-IN")
        b = await service.translate("   ", "hi-IN", "kn-IN")
        await service.client.aclose()
        return a, b

    a, b = run(go())
    assert a.kind == "passthrough" and a.text == "नमस्ते"
    assert b.kind == "passthrough" and b.text == ""


def test_driver_speech_is_not_matched_against_the_fixed_list():
    async def go():
        service = SpeechService(
            client_with(lambda request: httpx.Response(200, json={"translated_text": "रुकिए"}))
        )
        out = await service.translate("ನಿಲ್ಲಿಸಿ", "kn-IN", "hi-IN")
        await service.client.aclose()
        return out

    assert run(go()).kind == "machine"


def test_only_fixed_audio_is_cached(tmp_path):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(200, json={"audios": [base64.b64encode(b"audio").decode()]})

    async def go():
        service = SpeechService(client_with(handler), FileCache(tmp_path))
        await service.speak("ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ.", "kn-IN", cacheable=True)
        await service.speak("ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ.", "kn-IN", cacheable=True)  # served from the cache
        after_cached = calls["n"]
        await service.speak("something personal", "kn-IN")
        await service.speak("something personal", "kn-IN")  # never cached
        await service.client.aclose()
        return after_cached, calls["n"]

    after_cached, total = run(go())
    assert after_cached == 1
    assert total == 3


def test_speak_rejects_a_language_with_no_neutral_voice():
    async def go():
        service = SpeechService(client_with(explode))
        with pytest.raises(SpeechError) as info:
            await service.speak("hello", "ta-IN")
        await service.client.aclose()
        return info.value.code

    assert run(go()) == "unsupported_language"


def test_system_lines_are_spoken_and_unknown_ones_rejected(tmp_path):
    def handler(request):
        return httpx.Response(200, json={"audios": [base64.b64encode(b"a").decode()]})

    async def go():
        service = SpeechService(client_with(handler), FileCache(tmp_path))
        audio = await service.speak_system_line("boarding", "kn-IN")
        with pytest.raises(SpeechError) as info:
            await service.speak_system_line("nope", "kn-IN")
        await service.client.aclose()
        return audio.codec, info.value.code

    codec, code = run(go())
    assert codec == "mp3"
    assert code == "unknown_line"


# --- human-sounding voices for translated sentences -----------------------------------------------------------------------
def tts_service(seen, monkeypatch=None):
    def handler(request):
        import json

        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"audios": [base64.b64encode(b"AUDIO").decode()]})

    return SpeechService(client_with(handler), cache=None)


def test_a_translated_sentence_uses_the_conversation_voice_for_its_language():
    from app.speech import Translation

    seen = []
    service = tts_service(seen)
    run(service.speak_translation(Translation("ठीक है", "kn-IN", "hi-IN", "ठीक है मैडम", "machine")))
    run(service.speak_translation(Translation("ok", "hi-IN", "kn-IN", "ಸರಿ", "machine")))
    assert seen[0]["speaker"] == config.TRANSLATION_VOICES["hi-IN"]["speaker"] and seen[0]["speaker"].endswith("conversational")
    assert seen[1]["speaker"] == config.TRANSLATION_VOICES["kn-IN"]["speaker"]
    assert {s["speech_sample_rate"] for s in seen} == {config.TRANSLATION_SAMPLE_RATE}


def test_the_apps_own_lines_keep_the_neutral_announcement_voice():
    seen = []
    service = tts_service(seen)
    run(service.speak("बोर्डिंग", "hi-IN"))
    run(service.speak_system_line("route_check_rider", "hi-IN"))
    assert {s["speaker"] for s in seen} == {config.NEUTRAL_VOICES["hi-IN"]}
    assert all("pace" not in s and "temperature" not in s for s in seen)


def test_pace_and_temperature_are_sent_only_when_set(monkeypatch):
    from app.speech import Translation

    seen = []
    service = tts_service(seen)
    run(service.speak_translation(Translation("x", "kn-IN", "hi-IN", "ठीक है", "machine")))
    assert "pace" not in seen[0] and "temperature" not in seen[0]
    voices = {**config.TRANSLATION_VOICES, "hi-IN": {"speaker": "rahul_hi_conversational", "pace": 0.95, "temperature": 0.8}}
    monkeypatch.setattr(config, "TRANSLATION_VOICES", voices)
    run(service.speak_translation(Translation("x", "kn-IN", "hi-IN", "ठीक है", "machine")))
    assert (seen[1]["pace"], seen[1]["temperature"]) == (0.95, 0.8)


def test_changing_the_voice_never_serves_a_cached_clip_of_the_old_voice(tmp_path, monkeypatch):
    from app.speech import Translation

    seen = []
    handler = lambda request: (seen.append(request), httpx.Response(200, json={"audios": [base64.b64encode(b"A").decode()]}))[1]
    service = SpeechService(client_with(handler), FileCache(tmp_path))
    fixed = Translation("मीटर", "hi-IN", "kn-IN", "ಮೀಟರ್", "fixed", "meter", True)
    run(service.speak_translation(fixed))
    run(service.speak_translation(fixed))
    assert len(seen) == 1  # a fixed phrase is cached
    monkeypatch.setattr(config, "TRANSLATION_VOICES", {**config.TRANSLATION_VOICES, "kn-IN": {"speaker": "chaitra_kn_conversation", "pace": None, "temperature": None}})
    run(service.speak_translation(fixed))
    assert len(seen) == 2  # another voice: spoken again, not the old clip


# --- the driver is a man: his Kannada must come out in masculine Hindi -------------------------------------------------
def translate_payload(source_lang, target_lang):
    sent = {}

    def handler(request):
        import json as _json

        sent.update(_json.loads(request.content))
        return httpx.Response(200, json={"translated_text": "ok"})

    async def go():
        service = SpeechService(client_with(handler))
        await service.translate("some sentence", source_lang, target_lang)
        await service.client.aclose()

    run(go())
    return sent


def test_what_the_driver_says_is_translated_as_a_man_speaking():
    assert translate_payload("kn-IN", "hi-IN")["speaker_gender"] == "Male"


def test_what_she_says_does_not_name_a_gender():
    assert "speaker_gender" not in translate_payload("hi-IN", "kn-IN")

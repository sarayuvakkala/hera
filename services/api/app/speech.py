"""Speech layer: Sarvam speech-to-text, translation and neutral text-to-speech, plus the fixed phrases.

The key stays on the server and is never put in an error message. Without a key every call raises
KeyNotSet, which the API reports as "key not set" instead of crashing.

Not in this layer yet: voice cloning, speaker verification, and the ride logic that calls these.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from dataclasses import dataclass
from typing import Literal

import httpx

from . import config
from .cache import FileCache, make_key
from .phrases import SYSTEM_LINES, FixedPhrase, match_fixed_phrase

Codec = Literal["wav", "mp3"]
log = logging.getLogger("hera.speech")
RETRY_STATUS = frozenset({429, 502, 503, 504})
_QUOTES = "\"'“”‘’"


# --- Errors ---------------------------------------------------------------
class SpeechError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message


class KeyNotSet(SpeechError):
    def __init__(self) -> None:
        super().__init__("key_not_set", "SARVAM_API_KEY is not set")


class BadKey(SpeechError):
    def __init__(self) -> None:
        super().__init__("bad_key", "Sarvam rejected the API key")


class OutOfCredits(SpeechError):
    def __init__(self) -> None:
        super().__init__("out_of_credits", "Sarvam credits are used up")


# --- Results --------------------------------------------------------------
@dataclass(frozen=True)
class Transcript:
    text: str
    language: str  # e.g. "hi-IN", or "unknown"
    probability: float | None


@dataclass(frozen=True)
class Audio:
    data: bytes
    codec: Codec
    voice: Literal["neutral", "cloned"] = "neutral"


@dataclass(frozen=True)
class Translation:
    source_text: str
    source_lang: str
    target_lang: str
    text: str
    kind: Literal["fixed", "machine", "passthrough"]
    phrase_key: str | None = None
    verified: bool | None = None  # only meaningful for kind == "fixed"


def clean_translation(text: str) -> str:
    """Models sometimes wrap the sentence in quotes: strip one matching pair."""
    text = text.strip()
    if len(text) >= 2 and text[0] in _QUOTES and text[-1] in _QUOTES:
        text = text[1:-1].strip()
    return text


# --- Sarvam HTTP client -----------------------------------------------------
class SarvamClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = config.SARVAM_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 15.0,
        retries: int = 2,
        backoff: float = 0.4,
    ) -> None:
        self._key = api_key
        self._base_url = base_url
        self._transport = transport
        self._timeout = timeout
        self._retries = retries
        self._backoff = backoff
        self._http_client: httpx.AsyncClient | None = None

    def _http(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                base_url=self._base_url,
                headers={"api-subscription-key": self._key},
                timeout=self._timeout,
                transport=self._transport,
            )
        return self._http_client

    async def aclose(self) -> None:
        if self._http_client is not None:
            await self._http_client.aclose()
            self._http_client = None

    async def _send(self, path: str, **kwargs) -> dict:
        if not self._key:
            raise KeyNotSet()
        response: httpx.Response | None = None
        for attempt in range(self._retries + 1):
            last = attempt == self._retries
            try:
                response = await self._http().post(path, **kwargs)
            except httpx.TimeoutException as exc:
                if last:
                    raise SpeechError("timeout", path) from exc
                await asyncio.sleep(self._backoff * 2**attempt)
                continue
            except httpx.HTTPError as exc:
                raise SpeechError("network", type(exc).__name__) from exc
            if response.status_code in RETRY_STATUS and not last:
                await asyncio.sleep(self._backoff * 2**attempt)
                continue
            break

        assert response is not None
        status = response.status_code
        if status == 200:
            try:
                return response.json()
            except ValueError as exc:
                raise SpeechError("bad_response", "not JSON") from exc
        if status in (401, 403):
            raise BadKey()
        if status == 402:
            raise OutOfCredits()
        if status == 429:
            raise SpeechError("rate_limited", "Sarvam is rate limiting us")
        raise SpeechError("provider_error", f"HTTP {status}: {response.text[:200]}")

    async def transcribe(
        self, wav: bytes, *, mode: str = "transcribe", keyterms: tuple[str, ...] | list[str] = ()
    ) -> Transcript:
        """16 kHz mono WAV in; auto-detects the language. `keyterms` are words not to mishear."""
        if len(wav) > config.MAX_STT_BYTES:
            raise SpeechError("audio_too_long", "Sarvam REST accepts up to 30 seconds")
        data = {"model": config.STT_MODEL, "mode": mode}
        terms = [t for t in dict.fromkeys(keyterms) if t and len(t) <= 64][:50]
        if terms:
            data["keyterms"] = json.dumps(terms, ensure_ascii=False)
        body = await self._send(
            "/speech-to-text",
            files={"file": ("clip.wav", wav, "audio/wav")},
            data=data,
        )
        return Transcript(
            text=(body.get("transcript") or "").strip(),
            language=body.get("language_code") or "unknown",
            probability=body.get("language_probability"),
        )

    async def translate(
        self,
        text: str,
        source: str,
        target: str,
        *,
        model: str = config.TRANSLATE_MODEL,
        mode: str = config.TRANSLATE_MODE,
        speaker_gender: str | None = None,
    ) -> str:
        if len(text) > config.MAX_TRANSLATE_CHARS:
            raise SpeechError("text_too_long", f"over {config.MAX_TRANSLATE_CHARS} characters")
        payload = {
            "input": text,
            "source_language_code": source,
            "target_language_code": target,
            "model": model,
            "mode": mode,
            "numerals_format": "international",  # keep digits as digits (fares, plates)
        }
        if speaker_gender:
            payload["speaker_gender"] = speaker_gender  # "Male" or "Female": picks the right verb forms in Hindi
        body = await self._send("/translate", json=payload)
        out = body.get("translated_text")
        if not out:
            raise SpeechError("bad_response", "no translated_text")
        return clean_translation(out)

    async def transliterate(self, text: str, source: str, target: str) -> str:
        """The same words written in another script ("फोरम मॉल जाना है" -> "Forum mall jaana hai"), not translated."""
        if len(text) > config.MAX_TRANSLATE_CHARS:
            raise SpeechError("text_too_long", f"over {config.MAX_TRANSLATE_CHARS} characters")
        body = await self._send(
            "/transliterate",
            json={"input": text, "source_language_code": source, "target_language_code": target},
        )
        out = body.get("transliterated_text")
        if not out:
            raise SpeechError("bad_response", "no transliterated_text")
        return str(out).strip()

    async def synthesize(
        self, text: str, lang: str, *, speaker: str, codec: Codec = "mp3", rate: int = 22050,
        pace: float | None = None, temperature: float | None = None,
    ) -> bytes:
        if len(text) > config.MAX_TTS_CHARS:
            raise SpeechError("text_too_long", f"over {config.MAX_TTS_CHARS} characters")
        payload = {
            "text": text,
            "language_code": lang,
            "model": config.TTS_MODEL,
            "speaker": speaker,
            "speech_sample_rate": rate,
            "output_audio_codec": codec,
        }
        if pace is not None:
            payload["pace"] = pace
        if temperature is not None:
            payload["temperature"] = temperature
        body = await self._send("/text-to-speech", json=payload)
        audios = body.get("audios") or []
        if not audios:
            raise SpeechError("bad_response", "no audio returned")
        return base64.b64decode(audios[0])

    async def clone(self, text: str, lang: str, reference: bytes, *, codec: Codec = "mp3") -> bytes:
        """Speak `text` in the voice of `reference` (a short WAV, sent inline: no voice is saved at Sarvam).

        POST /voices/clone takes a multipart form; a JSON body is refused. `remove_background_noise` is off:
        turning it on adds about a second, and the time limit is tight.
        """
        if len(text) > config.MAX_CLONE_CHARS:
            raise SpeechError("text_too_long", f"over {config.MAX_CLONE_CHARS} characters")
        body = await self._send(
            "/voices/clone",
            files={"ref_audio": ("reference.wav", reference, "audio/wav")},
            data={"text": text, "language_code": lang, "output_audio_codec": codec, "remove_background_noise": "false"},
        )
        audio = body.get("audio_b64") or body.get("audio")
        if not audio:
            raise SpeechError("bad_response", "no audio returned")
        return base64.b64decode(audio)


# --- Service used by the ride logic ---------------------------------------
class SpeechService:
    def __init__(self, client: SarvamClient, cache: FileCache | None = None) -> None:
        self.client = client
        self._cache = cache

    @classmethod
    def from_settings(cls, settings: config.Settings) -> SpeechService:
        return cls(SarvamClient(settings.sarvam_api_key), FileCache(settings.cache_dir))

    async def transcribe(
        self, wav: bytes, *, mode: str = "transcribe", extra_terms: tuple[str, ...] = ()
    ) -> Transcript:
        """`extra_terms`: words specific to this ride, e.g. the destination's name."""
        return await self.client.transcribe(
            wav, mode=mode, keyterms=(*config.DEFAULT_KEYTERMS, *extra_terms)
        )

    async def transliterate(self, text: str, source_lang: str, target_lang: str) -> str:
        return await self.client.transliterate(text.strip(), source_lang, target_lang)

    async def translate(self, text: str, source_lang: str, target_lang: str) -> Translation:
        """Fixed Kannada for critical phrases; machine translation for everything else."""
        text = text.strip()
        if not text or source_lang == target_lang:
            return Translation(text, source_lang, target_lang, text, "passthrough")

        if target_lang == "kn-IN" and source_lang != "kn-IN":
            phrase = match_fixed_phrase(text)
            if phrase is not None:
                return Translation(
                    text, source_lang, target_lang, phrase.kannada, "fixed", phrase.key, phrase.verified
                )

        source = source_lang if source_lang in config.SUPPORTED_LANGUAGES else "auto"
        gender = config.DRIVER_SPEAKER_GENDER if source_lang == config.DRIVER_LANGUAGE else None
        translated = await self.client.translate(text, source, target_lang, speaker_gender=gender)
        return Translation(text, source_lang, target_lang, translated, "machine")

    async def speak(
        self, text: str, lang: str, *, cacheable: bool = False, codec: Codec = "mp3", conversation: bool = False
    ) -> Audio:
        """App voice. Cache only text that isn't personal (fixed phrases, system lines).

        `conversation=True` is for translated sentences: a human-sounding persona matched to who is talking
        (config.TRANSLATION_VOICES). Otherwise it is the app's own announcement voice (config.NEUTRAL_VOICES)."""
        if conversation and lang in config.TRANSLATION_VOICES:
            voice = config.TRANSLATION_VOICES[lang]
            speaker, pace, temperature = voice["speaker"], voice.get("pace"), voice.get("temperature")
            rate = config.TRANSLATION_SAMPLE_RATE
        else:
            speaker, pace, temperature, rate = config.NEUTRAL_VOICES.get(lang), None, None, 22050
        if speaker is None:
            raise SpeechError("unsupported_language", lang)
        key = make_key("tts", config.TTS_MODEL, speaker, lang, codec, str(rate), str(pace), str(temperature), text)
        if cacheable and self._cache is not None:
            hit = self._cache.get(key)
            if hit is not None:
                return Audio(hit, codec)
        data = await self.client.synthesize(
            text, lang, speaker=speaker, codec=codec, rate=rate, pace=pace, temperature=temperature
        )
        if cacheable and self._cache is not None:
            self._cache.put(key, data)
        return Audio(data, codec)

    async def speak_translation(self, translation: Translation) -> Audio:
        """Speak a translation. Only fixed phrases are cached; free speech never is."""
        return await self.speak(
            translation.text, translation.target_lang, cacheable=translation.kind == "fixed", conversation=True
        )

    @property
    def can_clone(self) -> bool:
        """Cloning needs the Sarvam key (the neutral voice does too, but a missing key must not look like a fault)."""
        return bool(getattr(self.client, "_key", ""))

    async def speak_cloned(
        self, translation: Translation, reference: bytes, *, timeout: float | None = None
    ) -> Audio:
        """Speak a translation in the voice of `reference`. If cloning is slower than CLONE_TIMEOUT_SECONDS, or
        fails for any reason, speak it in the neutral voice instead (the Audio says which it was). Cloned audio
        is never cached: it is somebody's words in somebody's voice."""
        limit = config.CLONE_TIMEOUT_SECONDS if timeout is None else timeout
        try:
            data = await asyncio.wait_for(
                self.client.clone(translation.text, translation.target_lang, reference), limit
            )
            return Audio(data, "mp3", "cloned")
        except (asyncio.TimeoutError, SpeechError) as exc:
            # No text, no audio and no names in the log: only why it fell back.
            log.warning("voice cloning fell back to the neutral voice (%s)", getattr(exc, "code", "timeout"))
            return await self.speak_translation(translation)

    async def speak_fixed(self, phrase: FixedPhrase) -> Audio:
        return await self.speak(phrase.kannada, "kn-IN", cacheable=True)

    async def speak_system_line(self, key: str, lang: str) -> Audio:
        try:
            text = SYSTEM_LINES[key][lang]
        except KeyError as exc:
            raise SpeechError("unknown_line", f"{key}/{lang}") from exc
        return await self.speak(text, lang, cacheable=True)

"""The setup-screen endpoints: /setup/enroll, /setup/phrases and /wake/check (PRD section 9).

  * /setup/enroll  : takes her three reading clips and her consent. If the speaker model is loaded it returns her
                     voiceprint (an opaque string the browser keeps on her device); if not (still downloading,
                     switched off, failed) it returns null and the app falls back to language routing. Voice
                     cloning is not built, so `cloning` is always "unavailable".
  * /setup/phrases : takes three recordings of her wake phrase, three of her safe phrase and (optional) three of
                     her own end-of-ride phrase, transcribes
                     them with the speech layer, and checks them with the enrollment rules. A rejected phrase
                     is a normal 200 with accepted=false and a reason; only unusable input is an HTTP error.
  * /wake/check    : is this short clip her wake phrase? The words, and (with a voiceprint and a loaded model)
                     her voice too; otherwise the words and the language.

Nothing is stored on the server. The texts go back to the browser, which keeps them on her device.

Errors are HTTP errors shaped {"detail": {"code": ..., "message": ...}}. With no speech key the endpoints
that need speech answer 503 with code "key_not_set" instead of crashing.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
from typing import Callable

from fastapi import APIRouter, HTTPException, Request
from starlette.datastructures import FormData, UploadFile

from . import config
from .cloning import reference_from_clips
from .matching import _agree, matches_phrase, phrase_score, validate_enrollment
from .models import EnrollResponse, PhrasesResponse, PlateReadRequest, PlateReadResponse, WakeCheckRequest, WakeCheckResponse
from .phrases import normalize
from .ride import LanguageRoutingJudge, SpeechLike
from .speaker import (
    BadVoiceprint,
    ClipTooShort,
    SpeakerAudioError,
    SpeakerService,
    SpeakerUnavailable,
    SpeakerVoiceJudge,
    VoiceUnreliable,
    decode_voiceprint,
    encode_voiceprint,
)
from .speech import SpeechError, Transcript
from .spoken_plate import plate_from_speech

CLIPS_PER_PHRASE = 3
log = logging.getLogger("hera.setup")
MAX_CLIP_BYTES = config.MAX_STT_BYTES  # one clip may not be longer than speech-to-text accepts (30 s)
TRUTHY = {"true", "1", "on", "yes"}

# How a speech problem is reported to the browser.
SPEECH_STATUS = {
    "key_not_set": 503,
    "out_of_credits": 503,
    "rate_limited": 503,
    "bad_key": 502,
    "network": 502,
    "provider_error": 502,
    "bad_response": 502,
    "timeout": 504,
    "audio_too_long": 413,
    "text_too_long": 413,
}


def http_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def speech_http_error(exc: SpeechError) -> HTTPException:
    return http_error(SPEECH_STATUS.get(exc.code, 502), exc.code, exc.message or exc.code)


async def read_form(request: Request) -> FormData:
    try:
        return await request.form()
    except Exception:  # not multipart, or a broken body
        raise http_error(422, "bad_form", "expected multipart/form-data") from None


async def read_clips(form: FormData, field: str, *, count: int = CLIPS_PER_PHRASE) -> list[bytes]:
    """The recordings sent as `field` or `field[]` (both spellings are accepted)."""
    files = [*form.getlist(field), *form.getlist(f"{field}[]")]
    if len(files) != count:
        raise http_error(422, "wrong_number_of_recordings", f"send exactly {count} recordings as '{field}' (got {len(files)})")
    clips: list[bytes] = []
    for item in files:
        if not isinstance(item, UploadFile):
            raise http_error(422, "not_a_file", f"every '{field}' must be an audio file")
        data = await item.read()
        if not data:
            raise http_error(422, "empty_recording", f"a '{field}' recording is empty")
        if len(data) > MAX_CLIP_BYTES:
            raise http_error(413, "recording_too_long", f"a '{field}' recording is longer than 30 seconds")
        clips.append(data)
    return clips


def log_levels(name: str, clips: list[bytes]) -> None:
    """Numbers only: how long and how loud each clip is. No text, no audio."""
    try:
        from .audio import read_wav

        stats = []
        for clip in clips:
            audio = read_wav(clip)
            stats.append(f"{len(audio) / 16000:.1f}s/peak {float(abs(audio).max()) if len(audio) else 0.0:.2f}")
        log.info("setup %s clips: %s", name, " | ".join(stats))
    except Exception:
        log.info("setup %s clips: could not be measured", name)


def log_takes(name: str, clips: list[bytes], transcripts: list[Transcript]) -> None:
    """Numbers only, so a rejected phrase can be explained without ever logging what she said:
    how long and how loud each take was, how many words and in which language it was heard, and how
    much the takes agree with each other (0-100). No text, no audio."""
    try:
        from .audio import read_wav

        stats = []
        for clip, heard in zip(clips, transcripts):
            audio = read_wav(clip)
            seconds = round(len(audio) / 16000, 1)
            peak = round(float(abs(audio).max()), 2) if len(audio) else 0.0
            stats.append(f"{seconds}s/peak {peak}/{len(heard.text.split())}w/{heard.language}")
        texts = [t.text for t in transcripts]
        agree = [round(_agree(texts[i], texts[j])) for i, j in ((0, 1), (0, 2), (1, 2))]
        log.info("setup %s takes: %s; agreement %s", name, " | ".join(stats), agree)
    except Exception:  # diagnostics must never break setup
        log.info("setup %s takes: could not be measured", name)


def build_router(get_speech: Callable[[], SpeechLike], get_speaker: Callable[[], SpeakerService]) -> APIRouter:
    router = APIRouter()

    @router.post("/setup/enroll", response_model=EnrollResponse)
    async def enroll(request: Request) -> EnrollResponse:
        form = await read_form(request)
        if str(form.get("consent", "")).strip().lower() not in TRUTHY:
            raise http_error(422, "consent_required", "her consent is needed before her voice is used (consent=true)")
        clips = await read_clips(form, "clips")
        # Her cloning sample: her three clips joined (about 10 s). It goes back to her device and is sent with
        # every ride; nothing is saved here or at the speech provider. Needs no model, only the speech key.
        sample = reference_from_clips(clips) if get_speech().can_clone else None
        clone = {"cloning": "ok", "voice_sample": base64.b64encode(sample).decode()} if sample else {"cloning": "unavailable"}
        speaker = get_speaker()
        if not speaker.is_loaded:  # still downloading, switched off or failed: carry on without a voiceprint
            return EnrollResponse(voiceprint=None, voice_id=None, voice_check="unavailable", **clone)
        log_levels("reading", clips)
        try:
            voiceprint = await speaker.enroll(clips)
        except SpeakerAudioError:
            log.info("setup enroll: the readings could not be read as audio")
            raise http_error(422, "bad_audio", "the clips could not be read as audio (16 kHz mono WAV is best)") from None
        except ClipTooShort as exc:
            log.info("setup enroll: a reading was too short")
            raise http_error(422, "recording_too_short", str(exc)) from None
        except VoiceUnreliable as exc:
            # Not a dead end: the app falls back to language routing (the documented fallback) and says so.
            log.info("setup enroll: voice check not reliable (genuine %.2f, impostor %.2f): %s", exc.genuine, exc.impostor, exc)
            return EnrollResponse(voiceprint=None, voice_id=None, voice_check="unreliable", **clone)
        except SpeakerUnavailable:  # too slow or the model failed: carry on without a voiceprint
            log.info("setup enroll: the speaker model was unavailable")
            return EnrollResponse(voiceprint=None, voice_id=None, voice_check="unavailable", **clone)
        log.info("setup enroll: voiceprint made (genuine %.2f, impostor %.2f)", voiceprint.genuine, voiceprint.impostor)
        return EnrollResponse(voiceprint=encode_voiceprint(voiceprint), voice_id=None, voice_check="ok", **clone)

    @router.post("/setup/phrases", response_model=PhrasesResponse)
    async def phrases(request: Request) -> PhrasesResponse:
        form = await read_form(request)
        wake_clips = await read_clips(form, "wake")
        safe_clips = await read_clips(form, "safe")
        has_end = bool(form.getlist("end") or form.getlist("end[]"))  # her end phrase is optional
        end_clips = await read_clips(form, "end") if has_end else []
        speech = get_speech()

        # Same speech-to-text settings as later in the ride, so what is stored is what will be heard.
        results = await asyncio.gather(
            *(speech.transcribe(clip) for clip in (*wake_clips, *safe_clips, *end_clips)), return_exceptions=True
        )
        for result in results:
            if isinstance(result, SpeechError):
                raise speech_http_error(result)
        for result in results:
            if isinstance(result, BaseException):
                raise result
        texts = [r.text for r in results if isinstance(r, Transcript)]

        n = CLIPS_PER_PHRASE
        transcripts = [r for r in results if isinstance(r, Transcript)]
        all_clips = (*wake_clips, *safe_clips, *end_clips)
        for index, name in enumerate(("wake", "safe", "end")[: 3 if has_end else 2]):
            lo, hi = index * n, (index + 1) * n
            log_takes(name, list(all_clips[lo:hi]), transcripts[lo:hi])
        verdict = validate_enrollment(texts[:n], texts[n : 2 * n], texts[2 * n :] if has_end else None)
        log.info("setup phrases verdict: accepted=%s reason=%s field=%s detail=%s",
                 verdict.accepted, verdict.reason, verdict.field, verdict.detail)
        return PhrasesResponse(
            accepted=verdict.accepted, wake_text=verdict.wake_text, safe_text=verdict.safe_text,
            end_text=verdict.end_text, reason=verdict.reason, field=verdict.field, message=verdict.message,
        )

    @router.post("/wake/check", response_model=WakeCheckResponse)
    async def wake_check(body: WakeCheckRequest) -> WakeCheckResponse:
        if len(normalize(body.wake_text).split()) < config.PHRASE_MIN_WORDS:
            raise http_error(422, "wake_text_too_short", f"wake_text must be at least {config.PHRASE_MIN_WORDS} words")
        speaker = get_speaker()
        voiceprint = None
        if body.voiceprint and speaker.is_loaded:
            try:
                voiceprint = decode_voiceprint(body.voiceprint)
            except BadVoiceprint as exc:
                raise http_error(422, "bad_voiceprint", f"{exc} (read the setup sentences again)") from None
            if voiceprint.model != speaker.model_name:
                raise http_error(422, "bad_voiceprint", "this voiceprint was made with a different model (read the setup sentences again)")
        try:
            wav = base64.b64decode(body.audio_b64, validate=True)
        except (binascii.Error, ValueError):
            raise http_error(422, "bad_audio", "audio_b64 is not valid base64") from None
        if not wav:
            raise http_error(422, "empty_recording", "the clip is empty")
        if len(wav) > MAX_CLIP_BYTES:
            raise http_error(413, "recording_too_long", "the clip is longer than 30 seconds")

        try:
            heard = await get_speech().transcribe(wav)
        except SpeechError as exc:
            raise speech_http_error(exc) from None

        text = heard.text.strip()
        score = phrase_score(text, body.wake_text) if text else 0.0
        # Her voice if there is a voiceprint and a loaded model; otherwise, automatically, the language.
        voice = await SpeakerVoiceJudge(speaker, voiceprint, LanguageRoutingJudge()).judge(wav, heard)
        voice_ok = voice.similarity is None or voice.similarity >= config.WAKE_SIMILARITY_MIN
        matched = bool(text) and matches_phrase(text, body.wake_text) and voice.speaker == "you" and voice_ok
        similarity = None if voice.similarity is None else round(voice.similarity, 3)
        return WakeCheckResponse(matched=matched, similarity=similarity, text_score=int(round(score)))

    @router.post("/plate/read", response_model=PlateReadResponse)
    async def plate_read(body: PlateReadRequest) -> PlateReadResponse:
        """She says the number plate instead of using the camera. Needs only the speech key, no ride."""
        try:
            wav = base64.b64decode(body.audio_b64, validate=True)
        except (binascii.Error, ValueError):
            raise http_error(422, "bad_audio", "audio_b64 is not valid base64") from None
        if not wav:
            raise http_error(422, "empty_recording", "the clip is empty")
        if len(wav) > MAX_CLIP_BYTES:
            raise http_error(413, "recording_too_long", "the clip is longer than 30 seconds")
        try:
            heard = await get_speech().transcribe(wav)
        except SpeechError as exc:
            raise speech_http_error(exc) from None
        plate = plate_from_speech(heard.text)
        log.info("plate read: %s", "plate made" if plate else "no plate in what was said")  # never the words
        return PlateReadResponse(plate=plate)

    return router

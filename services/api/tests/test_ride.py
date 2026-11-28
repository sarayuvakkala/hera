"""Offline tests for the ride state machine. Speech is a fake, alerts are the in-memory mock,
and time is a fake clock, so nothing here uses the network or any credits."""

import base64

import pytest

from app import config
from app.alerts import MockAlerts
from app.mock_route import MOCK_ROUTE
from app.models import (
    AskUserEvent,
    ErrorEvent,
    FareEvent,
    PlayAudioEvent,
    RouteAlertEvent,
    SosStateEvent,
    TranscriptEvent,
    UtteranceEvent,
)
from app.phrases import SYSTEM_LINES, match_fixed_phrase
from app.ride import LanguageRoutingJudge, Ride, RideConfig, RideState, VoiceResult
from app.route import offset_point
from app.speech import Audio, KeyNotSet, Transcript, Translation

WAKE = "chalo meera ride shuru karo"
SAFE = "amma kal neeli saree dhulwa dena"
PLATE = "KA05AB1234"
HI, KN = "hi-IN", "kn-IN"

MODEL_BY_TYPE = {
    "transcript": TranscriptEvent, "play_audio": PlayAudioEvent, "fare": FareEvent,
    "route_alert": RouteAlertEvent, "ask_user": AskUserEvent, "sos_state": SosStateEvent, "error": ErrorEvent,
}


# --- fakes ------------------------------------------------------------------------
class FakeClient:
    async def aclose(self):
        pass


class FakeSpeech:
    def __init__(self):
        self.client = FakeClient()
        self.heard: dict[bytes, Transcript] = {}
        self.transcribed: list[bytes] = []
        self.translations: list[tuple[str, str, str]] = []
        self.spoken: list[tuple[str, str]] = []
        self.fail_transcribe = None
        self.fail_translate = None
        self.fail_speak = None
        self.can_clone = False
        self.cloned: list[tuple[str, str, bytes]] = []  # (text, language, reference) of every cloned reply
        self.clone_fails = False

    async def transcribe(self, wav, **_):
        self.transcribed.append(wav)
        if self.fail_transcribe:
            raise self.fail_transcribe
        return self.heard[wav]

    async def translate(self, text, source_lang, target_lang):
        self.translations.append((text, source_lang, target_lang))
        if self.fail_translate:
            raise self.fail_translate
        phrase = match_fixed_phrase(text) if target_lang == KN and source_lang != KN else None
        if phrase:
            return Translation(text, source_lang, target_lang, phrase.kannada, "fixed", phrase.key, phrase.verified)
        return Translation(text, source_lang, target_lang, f"<{target_lang}> {text}", "machine")

    async def transliterate(self, text, source_lang, target_lang):
        return text

    async def speak(self, text, lang, *, cacheable=False):
        if self.fail_speak:
            raise self.fail_speak
        self.spoken.append((text, lang))
        return Audio(f"audio|{lang}|{text}".encode("utf-8"), "mp3")

    async def speak_translation(self, translation):
        return await self.speak(translation.text, translation.target_lang, cacheable=translation.kind == "fixed")

    async def speak_cloned(self, translation, reference):
        if self.clone_fails:  # what the real service does when cloning is too slow or fails
            return await self.speak_translation(translation)
        self.cloned.append((translation.text, translation.target_lang, reference))
        return Audio(f"clone|{translation.target_lang}|{translation.text}".encode("utf-8"), "mp3", "cloned")

    async def speak_system_line(self, key, lang):
        return await self.speak(SYSTEM_LINES[key][lang], lang, cacheable=True)


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class ScriptedVoice:
    """Voice results by transcript text; anything else is routed by language."""

    def __init__(self, table=None):
        self.table = table or {}
        self._fallback = LanguageRoutingJudge()

    async def judge(self, wav, heard):
        return self.table.get(heard.text) or await self._fallback.judge(wav, heard)


class Harness:
    def __init__(self, *, voice=None, language=HI, alerts=None):
        self.speech = FakeSpeech()
        self.alerts = alerts or MockAlerts()
        self.clock = Clock()
        cfg = RideConfig("r_test", language, PLATE, WAKE, SAFE, contacts=("Mom", "Priya"), origin=(12.9352, 77.6245))
        self.ride = Ride(cfg, self.speech, self.alerts, voice=voice, clock=self.clock)
        self._n = 0

    async def say(self, text, lang=HI, *, source="vad"):
        self._n += 1
        clip = f"clip-{self._n}".encode()
        self.speech.heard[clip] = Transcript(text, lang, 1.0)
        event = UtteranceEvent(seq=self._n, ts=self.clock(), source=source, audio_b64=base64.b64encode(clip).decode())
        return await self.ride.handle_utterance(event)


async def started(**kwargs) -> Harness:
    h = Harness(**kwargs)
    await h.ride.start()
    return h


def utterance_for(speech, seq, text, lang="hi-IN"):
    """A client `utterance` message whose audio the fake speech service will 'hear' as `text`."""
    import time

    clip = f"clip-{seq}".encode()
    speech.heard[clip] = Transcript(text, lang, 1.0)
    return {"type": "utterance", "seq": seq, "ts": time.time(), "source": "vad",
            "audio_b64": base64.b64encode(clip).decode()}


def types(events):
    return [e["type"] for e in events]


def of_type(events, type_):
    return [e for e in events if e["type"] == type_]


def sos_states(events):
    return [e["state"] for e in of_type(events, "sos_state")]


async def trigger_sos(h, how="safe"):
    return await h.say(SAFE if how == "safe" else "Hera help")


async def detour(h):
    """Drive off the route until the question 'is everything OK?' is asked; return those events."""
    for i in range(3):
        await h.ride.handle_location(*MOCK_ROUTE.point_at(1500 + i * 40), 10 * i)
    for i in range(3, 14):
        lat, lng = offset_point(MOCK_ROUTE.point_at(1500 + i * 40), east_m=-500)
        events = await h.ride.handle_location(lat, lng, 10 * i)
        if events:
            return events
    raise AssertionError("no detour question was asked")


# --- starting ---------------------------------------------------------------------
async def test_starting_announces_in_kannada_with_the_neutral_voice():
    h = Harness()
    events = await h.ride.start()
    assert types(events) == ["sos_state", "play_audio"]
    assert sos_states(events) == ["armed"]
    audio = events[1]
    assert (audio["voice"], audio["label"], audio["target"]) == ("neutral", "Hera", "speaker")
    assert h.speech.spoken == [(SYSTEM_LINES["boarding"][KN], KN)]
    assert h.ride.state is RideState.RIDING
    assert await h.ride.start() == []  # starting twice does nothing


async def test_the_wake_phrase_starts_an_idle_ride_but_only_in_her_voice():
    voice = ScriptedVoice({WAKE: VoiceResult("you", 0.5)})
    h = Harness(voice=voice)
    assert await h.say("ye kya hai") == []  # ordinary speech is ignored until she wakes Hera
    assert h.ride.state is RideState.IDLE
    assert await h.say(WAKE, KN) == []  # the driver's language: not her
    assert await h.say(WAKE) == []  # her words but a weak voice match (0.5 < 0.75)
    assert h.ride.state is RideState.IDLE

    h2 = Harness(voice=ScriptedVoice({WAKE: VoiceResult("you", 0.8)}))
    events = await h2.say(WAKE)
    assert h2.ride.state is RideState.RIDING
    assert "play_audio" in types(events)


# --- translating ------------------------------------------------------------------
async def test_her_speech_is_translated_to_kannada_and_spoken_to_the_driver():
    h = await started()
    events = await h.say("ye raasta bahut accha hai")
    transcript, audio = events[0], events[1]
    assert (transcript["speaker"], transcript["lang"]) == ("you", HI)
    assert transcript["translation"] == "<kn-IN> ye raasta bahut accha hai"
    assert (audio["target"], audio["voice"], audio["label"]) == ("speaker", "neutral", "Translated · AI voice")
    assert audio["id"] == transcript["id"]


async def test_the_drivers_speech_is_translated_to_her_language_for_her_earphones():
    h = await started()
    events = await h.say("ಮುಂದೆ ನೇರ ಹೋಗಬೇಕು", KN)
    assert types(events) == ["transcript", "play_audio"]
    assert events[0]["speaker"] == "driver"
    assert events[0]["translation"].startswith("<hi-IN>")
    assert events[1]["target"] == "earphone"
    assert ("ಮುಂದೆ ನೇರ ಹೋಗಬೇಕು", KN, HI) in h.speech.translations


async def test_a_critical_phrase_uses_the_fixed_kannada_not_machine_translation():
    h = await started()
    events = await h.say("यहाँ रोक दीजिए, मुझे उतरना है")
    assert events[0]["translation"] == "ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ, ನಾನು ಇಳಿಯಬೇಕು."


async def test_english_speakers_are_translated_to_and_from_english():
    h = await started(language="en-IN")
    await h.say("how is the traffic", "en-IN")
    events = await h.say("ಟ್ರಾಫಿಕ್ ಇಲ್ಲ", KN)
    assert events[0]["translation"].startswith("<en-IN>")


async def test_an_unknown_language_is_shown_but_not_translated():
    h = await started()
    events = await h.say("வணக்கம்", "ta-IN")
    assert types(events) == ["transcript"]
    assert (events[0]["speaker"], events[0]["translation"]) == ("unknown", None)
    assert h.speech.translations == []


async def test_hold_to_talk_always_counts_as_her():
    h = await started()
    events = await h.say("ye raasta accha hai", KN, source="hold")  # even if the language looks like the driver's
    assert events[0]["speaker"] == "you"


# --- echo -------------------------------------------------------------------------
async def test_hera_hearing_its_own_voice_is_dropped():
    h = await started()
    first = await h.say("ye raasta bahut accha hai")
    played = first[0]["translation"]
    calls = len(h.speech.translations)
    assert await h.say(played, KN) == []  # the same Kannada text coming back through the microphone
    assert len(h.speech.translations) == calls


async def test_the_same_words_a_while_later_are_not_an_echo():
    h = await started()
    first = await h.say("ye raasta bahut accha hai")
    h.clock.advance(config.ECHO_WINDOW_SECONDS + 5)
    assert types(await h.say(first[0]["translation"], KN)) == ["transcript", "play_audio"]


# --- fare -------------------------------------------------------------------------
async def test_her_first_words_trigger_the_fare_quote():
    h = await started()
    events = await h.say("Indiranagar metro jaana hai")
    assert types(events) == ["transcript", "play_audio", "fare", "ask_user", "play_audio"]
    fare = events[2]
    assert (fare["state"], fare["meter"], fare["quoted"]) == ("quoted", 126, None)
    assert "₹126" in events[3]["prompt_text"]
    assert events[3]["audio_b64"]
    assert any("₹126" in t and lang == KN for t, lang in h.speech.spoken)  # the driver is told in Kannada too
    assert h.ride.fare.stage == "quoted"


async def test_the_fare_locks_when_both_say_yes_and_the_answers_are_not_translated():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    calls = len(h.speech.translations)
    assert await h.say("haan") == []  # her yes, not forwarded to the driver
    events = await h.say("ಹೌದು", KN)  # his yes
    assert [(e["state"], e["meter"], e["quoted"]) for e in of_type(events, "fare")] == [("locked", 126, None)]
    assert h.ride.fare.agreed == 126
    assert len(h.speech.translations) == calls


async def test_one_yes_is_not_enough_and_a_no_starts_over():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    await h.say("haan")
    assert h.ride.fare.stage == "quoted"
    await h.say("ಬೇಡ", KN)  # the driver says no: confirmations reset
    assert await h.say("ಹೌದು", KN) == []  # his yes alone does not lock it any more
    assert h.ride.fare.stage == "quoted"


async def test_a_higher_quote_is_a_dispute_she_settles_by_voice():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    events = await h.say("೨೦೦ ಆಗುತ್ತೆ", KN)  # Kannada digits: 200
    assert events[0]["translation"].startswith("<hi-IN>")  # she still hears what he said
    fare = of_type(events, "fare")[0]
    assert (fare["state"], fare["meter"], fare["quoted"]) == ("disputed", 126, 200)
    prompt = of_type(events, "ask_user")[0]["prompt_text"]
    assert "₹200" in prompt and "₹126" in prompt

    settled = await h.say("meter se chalo")
    assert [(e["state"], e["meter"], e["quoted"]) for e in of_type(settled, "fare")] == [("locked", 126, None)]
    assert h.ride.fare.agreed == 126
    assert types(settled)[-1] == "play_audio"  # the driver is told the meter fare in Kannada


async def test_accepting_the_higher_quote_locks_that_amount():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    await h.say("200 aagutte", KN)
    events = await h.say("haan theek hai")
    fare = of_type(events, "fare")[0]
    assert (fare["state"], fare["meter"], fare["quoted"]) == ("locked", 126, 200)
    assert h.ride.fare.agreed == 200


async def test_saying_no_to_the_higher_quote_uses_the_meter():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    await h.say("200 aagutte", KN)
    await h.say("nahi")
    assert h.ride.fare.agreed == 126


async def test_a_lower_quote_locks_at_the_lower_price():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    events = await h.say("100 aagutte", KN)
    fare = of_type(events, "fare")[0]
    assert (fare["state"], fare["quoted"]) == ("locked", 100)
    assert h.ride.fare.agreed == 100


async def test_a_number_before_any_quote_does_nothing_to_the_fare():
    h = await started()
    events = await h.say("200 aagutte", KN)
    assert of_type(events, "fare") == []
    assert h.ride.fare.stage == "none"


async def test_a_short_sentence_with_a_yes_or_no_word_in_it_is_still_conversation():
    # "no traffic" must not be taken as a "no" to the fare question
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    events = await h.say("ಟ್ರಾಫಿಕ್ ಇಲ್ಲ", KN)
    assert types(events) == ["transcript", "play_audio"]
    assert h.ride.fare.stage == "quoted"


async def test_traffic_nahi_does_not_answer_the_route_question_and_cannot_raise_a_false_alarm():
    h = await started()
    await detour(h)
    events = await h.say("traffic nahi")
    assert of_type(events, "route_alert") == []
    assert "route_check" in h.ride._pending
    assert h.alerts.records == []


async def test_a_long_sentence_is_conversation_not_an_answer_to_the_fare_question():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    events = await h.say("haan bhaiya aap yahan se left le lo please")
    assert types(events) == ["transcript", "play_audio"]
    assert h.ride.fare.stage == "quoted"


# --- the silent alarm ----------------------------------------------------------------
async def test_the_safe_phrase_alerts_the_family_and_shows_nothing():
    h = await started()
    await h.ride.handle_location(12.9530, 77.6400, 5.0)
    events = await trigger_sos(h)
    assert types(events) == ["sos_state", "sos_state"]
    assert sos_states(events) == ["alerting", "countdown"]
    (record,) = h.alerts.of_kind("family_alert")
    assert record.reason == "safe_phrase"
    assert PLATE in record.text and "12.95300,77.64000" in record.text
    assert h.speech.translations == []  # nothing was translated for the driver
    assert not any(SAFE in text for text, _ in h.speech.spoken)  # nothing was spoken in the auto
    assert [e for e in events if e["type"] in ("transcript", "play_audio", "ask_user", "fare")] == []


async def test_the_safe_phrase_works_in_devanagari_and_the_help_phrase_too():
    h = await started()
    assert sos_states(await h.say("अम्मा कल नीली साड़ी धुलवा देना")) == ["alerting", "countdown"]
    h2 = await started()
    assert sos_states(await h2.say("Hera help")) == ["alerting", "countdown"]
    assert h2.alerts.of_kind("family_alert")[0].reason == "help"


async def test_the_alarm_works_before_the_ride_has_started():
    h = Harness()
    assert sos_states(await trigger_sos(h)) == ["alerting", "countdown"]


async def test_a_second_trigger_during_the_countdown_does_nothing():
    h = await started()
    await trigger_sos(h)
    assert await trigger_sos(h) == []
    assert await trigger_sos(h, "help") == []
    assert len(h.alerts.of_kind("family_alert")) == 1


async def test_the_driver_cannot_set_off_the_alarm_and_is_never_translated():
    h = await started()
    assert await h.say("Hera help", KN) == []
    assert h.alerts.records == []
    assert h.speech.translations == []


async def test_a_weak_voice_match_does_not_set_off_the_alarm_but_the_phrase_is_still_not_translated():
    h = await started(voice=ScriptedVoice({SAFE: VoiceResult("you", 0.5)}))
    assert await h.say(SAFE) == []
    assert h.alerts.records == [] and h.speech.translations == []

    h2 = await started(voice=ScriptedVoice({SAFE: VoiceResult("you", config.SAFE_SIMILARITY_MIN)}))
    assert sos_states(await h2.say(SAFE)) == ["alerting", "countdown"]


async def test_hold_to_talk_can_set_off_the_alarm():
    h = await started()
    assert sos_states(await h.say("Hera help", KN, source="hold")) == ["alerting", "countdown"]


async def test_the_alarm_still_goes_out_when_speech_and_the_family_channel_fail():
    class BrokenAlerts(MockAlerts):
        async def family_alert(self, info):
            raise RuntimeError("network down")

    h = await started(alerts=BrokenAlerts())
    h.speech.fail_speak = KeyNotSet()
    events = await trigger_sos(h)
    assert sos_states(events) == ["alerting", "countdown"]
    assert any(a.kind == "sos_error" for a in h.ride.alert_log)


async def test_during_an_alarm_the_ride_shares_location_at_most_every_ten_seconds():
    h = await started()
    await h.ride.handle_location(12.94, 77.63, 1.0)
    assert h.alerts.of_kind("location_update") == []  # no alarm yet: nothing is shared
    await trigger_sos(h)
    h.clock.advance(11)
    await h.ride.handle_location(12.95, 77.64, 2.0)
    assert len(h.alerts.of_kind("location_update")) == 1
    h.clock.advance(3)
    await h.ride.handle_location(12.96, 77.65, 3.0)
    assert len(h.alerts.of_kind("location_update")) == 1  # too soon
    h.clock.advance(8)
    await h.ride.handle_location(12.97, 77.66, 4.0)
    assert len(h.alerts.of_kind("location_update")) == 2
    await h.say("Hera cancel")
    h.clock.advance(60)
    await h.ride.handle_location(12.98, 77.67, 5.0)
    assert len(h.alerts.of_kind("location_update")) == 2  # cancelled: no more location is shared


# --- the countdown and the simulated 112 ---------------------------------------------
async def test_after_twenty_seconds_the_simulated_112_message_is_sent_once():
    h = await started()
    await trigger_sos(h)
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS - 1)
    assert await h.ride.tick() == []
    h.clock.advance(1)
    events = await h.ride.tick()
    assert types(events) == ["sos_state"] and sos_states(events) == ["simulated_112"]
    (record,) = h.alerts.of_kind("simulated_112")
    assert set(record.messages) == {KN, HI, "en-IN"}
    assert record.messages["en-IN"].startswith("Automated alert from Hera on behalf of a passenger")
    assert all("KA 05 AB 1234" in text for text in record.messages.values())
    assert set(record.audio_languages) == {KN, HI, "en-IN"}
    h.clock.advance(60)
    assert await h.ride.tick() == []  # never twice


async def test_the_112_message_is_never_played_aloud_in_the_auto():
    h = await started()
    await trigger_sos(h)
    h.clock.advance(30)
    events = await h.ride.tick()
    assert [e for e in events if e["type"] == "play_audio"] == []


async def test_the_112_message_still_goes_out_without_audio_if_speech_is_down():
    h = await started()
    await trigger_sos(h)
    h.speech.fail_speak = KeyNotSet()
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]
    (record,) = h.alerts.of_kind("simulated_112")
    assert record.audio_languages == () and record.messages


# --- cancelling ---------------------------------------------------------------------
async def test_her_voice_can_cancel_during_the_countdown():
    h = await started(voice=ScriptedVoice({"Hera cancel": VoiceResult("you", 0.85)}))
    await trigger_sos(h)
    events = await h.say("Hera cancel")
    assert sos_states(events) == ["cancelled"]
    assert len(h.alerts.of_kind("family_cancelled")) == 1
    h.clock.advance(60)
    assert await h.ride.tick() == []
    assert h.alerts.of_kind("simulated_112") == []


async def test_the_drivers_voice_can_never_cancel():
    h = await started()
    await trigger_sos(h)
    assert await h.say("Hera cancel", KN) == []
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_cancelling_needs_a_strong_voice_match():
    h = await started(voice=ScriptedVoice({"Hera cancel": VoiceResult("you", 0.7)}))
    await trigger_sos(h)
    assert await h.say("Hera cancel") == []  # 0.7 is below the 0.8 needed to cancel
    h2 = await started(voice=ScriptedVoice({"Hera cancel": VoiceResult("you", config.CANCEL_SIMILARITY_MIN)}))
    await trigger_sos(h2)
    assert sos_states(await h2.say("Hera cancel")) == ["cancelled"]


async def test_a_negated_cancel_does_not_cancel():
    h = await started()
    await trigger_sos(h)
    assert await h.say("Hera don't cancel") == []
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_cancel_after_the_112_message_has_gone_does_nothing():
    h = await started()
    await trigger_sos(h)
    h.clock.advance(30)
    await h.ride.tick()
    assert await h.say("Hera cancel") == []
    assert h.alerts.of_kind("family_cancelled") == []


async def test_a_cancel_with_nothing_to_cancel_is_not_translated_to_the_driver():
    h = await started()
    assert await h.say("Hera cancel") == []
    assert h.speech.translations == []


async def test_after_cancelling_she_can_raise_the_alarm_again():
    h = await started()
    await trigger_sos(h)
    await h.say("Hera cancel")
    assert sos_states(await trigger_sos(h)) == ["alerting", "countdown"]
    assert len(h.alerts.of_kind("family_alert")) == 2


# --- route watch -------------------------------------------------------------------
async def test_a_normal_drive_never_asks_a_question():
    h = await started()
    events = []
    for i in range(int(MOCK_ROUTE.length_m // 80) + 1):
        events += await h.ride.handle_location(*MOCK_ROUTE.point_at(i * 80), i * 10)
    assert events == []
    assert h.ride.arrived


async def test_a_detour_asks_her_quietly_and_tells_the_driver_in_kannada():
    h = await started()
    events = await detour(h)
    assert types(events) == ["route_alert", "ask_user", "play_audio"]
    assert (events[0]["kind"], events[0]["state"]) == ("detour", "asking")
    assert events[1]["prompt_text"] == SYSTEM_LINES["route_check_rider"][HI]
    assert events[1]["audio_b64"]
    assert (events[2]["voice"], events[2]["label"]) == ("neutral", "Hera")
    assert (SYSTEM_LINES["route_check_driver"][KN], KN) in h.speech.spoken


async def test_saying_she_is_ok_stops_the_question_without_an_alarm():
    h = await started()
    await detour(h)
    events = await h.say("haan")
    assert [(e["kind"], e["state"]) for e in of_type(events, "route_alert")] == [("detour", "ok")]
    assert h.alerts.records == []
    h.clock.advance(60)
    assert await h.ride.tick() == []  # the question is closed: no timeout later


async def test_saying_no_raises_the_silent_alarm():
    h = await started()
    await detour(h)
    events = await h.say("nahi")
    assert [(e["kind"], e["state"]) for e in of_type(events, "route_alert")] == [("detour", "escalating")]
    assert sos_states(events) == ["alerting", "countdown"]
    assert h.alerts.of_kind("family_alert")[0].reason == "route:detour"


async def test_no_answer_in_twenty_seconds_counts_as_not_ok():
    h = await started()
    await detour(h)
    h.clock.advance(config.ASK_TIMEOUT_SECONDS - 1)
    assert await h.ride.tick() == []
    h.clock.advance(1)
    events = await h.ride.tick()
    assert [e["state"] for e in of_type(events, "route_alert")] == ["escalating"]
    assert sos_states(events) == ["alerting", "countdown"]


async def test_only_she_can_answer_the_route_question():
    h = await started()
    await detour(h)
    events = await h.say("ಹೌದು", KN)  # the driver's yes is just conversation
    assert of_type(events, "route_alert") == []
    assert "route_check" in h.ride._pending


async def test_a_long_unrelated_sentence_does_not_answer_the_question():
    h = await started()
    await detour(h)
    events = await h.say("bhaiya yahan se left lo phir seedha chalte raho")
    assert of_type(events, "route_alert") == []
    assert "route_check" in h.ride._pending


async def test_the_help_phrase_beats_a_pending_question():
    h = await started()
    await detour(h)
    assert sos_states(await h.say("Hera help")) == ["alerting", "countdown"]


async def test_the_simulate_buttons_ask_the_same_question():
    h = await started()
    events = await h.ride.handle_simulate("long_stop")
    assert (events[0]["kind"], events[0]["state"]) == ("long_stop", "asking")
    assert await h.ride.handle_simulate("detour") == []  # already asking
    assert await h.ride.handle_simulate("nonsense") == []


async def test_simulate_does_nothing_before_the_ride_or_during_an_alarm():
    assert await Harness().ride.handle_simulate("detour") == []
    h = await started()
    await trigger_sos(h)
    assert await h.ride.handle_simulate("detour") == []


async def test_after_she_says_ok_the_same_detour_does_not_ask_again_straight_away():
    h = await started()
    await detour(h)
    await h.say("haan")
    events = []
    for i in range(14, 24):  # still off the route, 10 more seconds each
        lat, lng = offset_point(MOCK_ROUTE.point_at(1500 + (i % 30) * 40), east_m=-500)
        events += await h.ride.handle_location(lat, lng, 10 * i)
    assert events == []  # quiet for the cooldown


# --- ending ------------------------------------------------------------------------
async def test_her_wake_phrase_plus_ride_khatam_ends_the_ride_and_speaks_the_fare():
    h = await started()
    await h.say("Indiranagar metro jaana hai")
    await h.say("haan")
    await h.say("ಹೌದು", KN)
    h.clock.advance(1260)
    events = await h.say("chalo meera ride khatam")
    assert types(events) == ["play_audio", "play_audio"]
    assert h.ride.state is RideState.ENDED
    assert any("₹126" in text and lang == HI for text, lang in h.speech.spoken)
    assert any("₹126" in text and lang == KN for text, lang in h.speech.spoken)
    summary = h.ride.summary()
    assert (summary.fare_locked, summary.duration_s) == (126, 1260)
    assert "fare_locked" in [a.kind for a in summary.alerts]
    assert await h.say("kuch bhi") == []  # nothing is handled after the ride


async def test_ending_without_a_fare_says_so_plainly():
    h = await started()
    await h.say("chalo meera ride khatam")
    assert h.ride.summary().fare_locked is None
    assert any(text.startswith("सवारी पूरी हुई") and "₹" not in text for text, _ in h.speech.spoken)


async def test_the_driver_cannot_end_the_ride():
    h = await started()
    assert await h.say("chalo meera ride khatam", KN) == []
    assert h.ride.state is RideState.RIDING


async def test_the_wake_phrase_alone_does_not_end_the_ride_and_is_not_translated():
    h = await started()
    assert await h.say(WAKE) == []
    assert h.ride.state is RideState.RIDING
    assert h.speech.translations == []


async def test_the_ride_cannot_be_ended_by_voice_during_an_alarm_countdown():
    h = await started()
    await trigger_sos(h)
    assert await h.say("chalo meera ride khatam") == []
    assert h.ride.state is RideState.RIDING


async def test_the_countdown_keeps_running_after_the_ride_is_ended_from_the_phone():
    h = await started()
    await trigger_sos(h)
    await h.ride.end_ride()  # e.g. the end button
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_an_ended_ride_is_forgotten_after_a_while_unless_an_alarm_is_running():
    h = await started()
    await h.ride.end_ride()
    assert not h.ride.expired(h.clock())
    h.clock.advance(config.RIDE_KEEP_SECONDS + 1)
    assert h.ride.expired(h.clock())

    h2 = await started()
    await trigger_sos(h2)
    await h2.ride.end_ride()
    h2.clock.advance(config.RIDE_KEEP_SECONDS + 1)
    assert not h2.ride.expired(h2.clock())


# --- when speech fails ----------------------------------------------------------------
async def test_a_translation_failure_still_shows_what_was_said_and_names_the_problem():
    h = await started()
    h.speech.fail_translate = KeyNotSet()
    events = await h.say("ye raasta accha hai")
    assert types(events) == ["transcript", "error"]
    assert events[0]["translation"] is None
    assert events[1]["code"] == "key_not_set"


async def test_a_transcription_failure_is_reported_not_raised():
    h = await started()
    h.speech.fail_transcribe = KeyNotSet()
    events = await h.say("anything")
    assert types(events) == ["error"] and events[0]["code"] == "key_not_set"


async def test_bad_audio_and_silence_are_handled():
    h = await started()
    bad = UtteranceEvent(seq=1, ts=1.0, source="vad", audio_b64="not base64!!")
    assert (await h.ride.handle_utterance(bad))[0]["code"] == "bad_audio"
    assert await h.say("   ") == []


async def test_questions_still_reach_her_as_text_when_speech_is_down():
    h = await started()
    await h.say("Indiranagar metro jaana hai")  # speech works so far
    h.speech.fail_speak = KeyNotSet()  # now it goes down
    events = await detour(h)
    ask = of_type(events, "ask_user")[0]
    assert ask["prompt_text"] and ask["audio_b64"] is None


# --- the outbox and the contract -----------------------------------------------------------
async def test_published_events_wait_in_order_and_the_oldest_are_dropped_when_full():
    h = await started()
    h.ride.publish([{"type": "status", "n": i} for i in range(3)])
    assert [(await h.ride.next_event())["n"] for _ in range(3)] == [0, 1, 2]

    h.ride.publish([{"type": "status", "n": i} for i in range(h.ride._outbox.maxsize + 5)])
    assert (await h.ride.next_event())["n"] == 5  # the first five were dropped


async def test_every_event_matches_the_api_contract():
    h = await started(voice=ScriptedVoice({"Hera cancel": VoiceResult("you", 0.9)}))
    events = []
    events += await h.say("Indiranagar metro jaana hai")
    events += await h.say("haan")
    events += await h.say("200 aagutte", KN)
    events += await h.say("meter se chalo")
    events += await detour(h)
    events += await h.say("nahi")
    events += await h.say("Hera cancel")
    events += await h.say("வணக்கம்", "ta-IN")
    h.speech.fail_translate = KeyNotSet()
    events += await h.say("kuch bhi")
    assert events
    for event in events:
        MODEL_BY_TYPE[event["type"]].model_validate(event)

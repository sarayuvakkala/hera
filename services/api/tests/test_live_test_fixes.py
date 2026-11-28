"""What the first live test with a real phone found (28 Nov, Hyderabad):
the driver's "10 more minutes" locked the fare at Rs 10; a phone on a desk asked "Route changed?" after 3 minutes and then
told her family; her safe phrase, cancel and end phrase seemed to do nothing, with no trace of why."""

import base64
import logging

from app import config
from app.alerts import MockAlerts
from app.matching import check_sos, matches_phrase, phrase_score
from app.models import UtteranceEvent
from app.phrases import SYSTEM_LINES, fold, normalize
from app.ride import Ride, RideConfig, RideState
from app.speech import Transcript
from tests.test_ride import HI, KN, FakeSpeech, Clock, ScriptedVoice, started, types
from app.ride import VoiceResult

SAID = "इंदिरानगर मेट्रो जाना है"


def of_type(events, kind):
    return [e for e in events if e["type"] == kind]


# --- a time is not a price -----------------------------------------------------------------------------------------------
async def test_the_driver_saying_how_many_minutes_does_not_lock_the_fare():
    h = await started()
    await h.say(SAID)
    assert h.ride.fare.stage == "quoted"
    events = await h.say("ಇನ್ನೂ 10 ನಿಮಿಷ ಆಗುತ್ತೆ ಮೇಡಂ.", KN)
    assert of_type(events, "fare") == [] and h.ride.fare.stage == "quoted"


async def test_a_price_said_after_the_minutes_still_locks_the_fare():
    h = await started()
    await h.say(SAID)
    await h.say("ಇನ್ನೂ 10 ನಿಮಿಷ ಆಗುತ್ತೆ ಮೇಡಂ.", KN)
    events = await h.say("120 ರೂಪಾಯಿ ಆಗುತ್ತೆ ಮೇಡಂ.", KN)
    fare = of_type(events, "fare")[0]
    assert (fare["state"], fare["quoted"]) == ("locked", 120)


# --- the long-stop question says what happened ------------------------------------------------------------------------
async def test_a_long_stop_is_asked_about_as_a_stop_not_as_a_changed_route():
    h = await started()
    events = await h.ride.handle_simulate("long_stop")
    assert of_type(events, "ask_user")[0]["prompt_text"] == SYSTEM_LINES["long_stop_rider"]["hi-IN"]
    assert (SYSTEM_LINES["long_stop_driver"]["kn-IN"], KN) in h.speech.spoken
    assert "रास्ता" not in of_type(events, "ask_user")[0]["prompt_text"]


async def test_a_detour_is_still_asked_about_as_a_changed_route():
    h = await started()
    events = await h.ride.handle_simulate("detour")
    assert of_type(events, "ask_user")[0]["prompt_text"] == SYSTEM_LINES["route_check_rider"]["hi-IN"]


# --- speaking is not "no answer" ---------------------------------------------------------------------------------------
async def test_she_talking_to_the_driver_gets_one_more_window_before_her_family_is_told():
    h = await started()
    await h.ride.handle_simulate("long_stop")
    pending = h.ride._pending["route_check"]
    first_deadline = pending.deadline
    h.clock.advance(10)
    await h.say("भैया यहाँ से सीधे चलिए ना, मुझे जल्दी पहुँचना है", HI)  # not a yes or a no
    assert pending.extensions == 1 and pending.deadline == first_deadline + config.ASK_TIMEOUT_SECONDS
    h.clock.advance(15)  # past the first deadline, inside the extended one
    assert [e for e in await h.ride.tick() if e["type"] == "route_alert"] == []
    h.clock.advance(20)  # past the extended one too
    assert [e["state"] for e in await h.ride.tick() if e["type"] == "route_alert"] == ["escalating"]


async def test_she_gets_only_one_extra_window():
    h = await started()
    await h.ride.handle_simulate("long_stop")
    pending = h.ride._pending["route_check"]
    await h.say("भैया यहाँ से सीधे चलिए ना, मुझे जल्दी पहुँचना है", HI)
    deadline = pending.deadline
    await h.say("और भैया आगे ट्रैफिक कैसा है, कहीं जाम तो नहीं", HI)
    assert pending.extensions == 1 and pending.deadline == deadline


async def test_the_driver_talking_does_not_buy_more_time():
    h = await started()
    await h.ride.handle_simulate("long_stop")
    pending = h.ride._pending["route_check"]
    deadline = pending.deadline
    await h.say("ಯಾಕೆ ಏನಾಯ್ತು ಮೇಡಂ ಎಲ್ಲಾ ಸರಿ ಇದೆಯಾ", KN)
    assert pending.extensions == 0 and pending.deadline == deadline


async def test_a_clear_yes_still_ends_the_question_at_once():
    h = await started()
    await h.ride.handle_simulate("long_stop")
    events = await h.say("हाँ, सब ठीक है", HI)
    assert [e["state"] for e in of_type(events, "route_alert")] == ["ok"]


# --- the same phrase, spelled differently --------------------------------------------------------------------------------
def test_the_nukta_dot_and_composed_letters_do_not_matter_for_comparing():
    assert fold("सफ़र") == fold("सफर") and fold("ख़त्म") == fold("खत्म") and fold("साड़ी") == fold("साडी")
    assert normalize("ड़") == normalize("ड़")  # ड़ typed as one character or as ड and a dot
    assert normalize("साड़ी") == "साड़ी"  # what is shown and stored keeps its dot


SAFE = "माँ कल नीली साड़ी धुलवा देना"
SAFE_ONE_CHARACTER = SAFE.replace("ड़", "ड़")  # as a phone keyboard may type it


def test_the_safe_phrase_is_recognised_however_the_keyboard_and_the_speech_to_text_spell_it():
    for typed in (SAFE, SAFE_ONE_CHARACTER, "मां कल नीली साडी धुलवा देना"):
        for heard in ("माँ, कल नीली साड़ी धुलवा देना।", "मां कल नीली साडी धुलवा देना", "माँ कल नीली साड़ी धुलवा देना"):
            assert check_sos(heard, typed) == "safe_phrase", (typed, heard)


def test_the_words_match_in_full_not_only_by_sound_when_only_the_dot_differs():
    assert phrase_score("हेरा, सफर ख़त्म करो।", "हेरा सफ़र खत्म करो") == 100
    assert phrase_score("माँ कल नीली साडी धुलवा देना", SAFE_ONE_CHARACTER) == 100


def test_the_end_phrase_is_recognised_with_or_without_the_dot():
    end = "हेरा सफ़र खत्म करो"
    for heard in ("हेरा, सफर ख़त्म करो।", "हेरा सफर खत्म करो", "हेरा सफ़र खत्म करो", "Hera safar khatam karo"):
        assert matches_phrase(heard, end), heard


async def ride_with(safe=SAFE, end="हेरा सफ़र खत्म करो", voice=None):
    speech, clock = FakeSpeech(), Clock()
    cfg = RideConfig("r_t", HI, "TS03MF4477", "चलो हेरा सफ़र शुरू करो", safe, contacts=("Amma",), origin=(17.44, 78.37), end_text=end)
    ride = Ride(cfg, speech, MockAlerts(), voice=voice, clock=clock)
    await ride.start()
    n = 0

    async def say(text, lang=HI, source="vad"):
        nonlocal n
        n += 1
        clip = f"c{n}".encode()
        speech.heard[clip] = Transcript(text, lang, 1.0)
        return await ride.handle_utterance(UtteranceEvent(seq=n, ts=clock(), source=source, audio_b64=base64.b64encode(clip).decode()))

    return ride, say, speech, clock


async def test_a_safe_phrase_typed_on_a_phone_keyboard_still_raises_the_alarm():
    ride, say, speech, _ = await ride_with(safe=SAFE_ONE_CHARACTER)
    events = await say("माँ, कल नीली साड़ी धुलवा देना।")
    assert [e["state"] for e in of_type(events, "sos_state")] == ["alerting", "countdown"]
    assert speech.translations == []  # and it was never translated for the driver


async def test_the_end_phrase_as_the_speech_to_text_writes_it_ends_the_ride():
    ride, say, _, _ = await ride_with()
    await say("हेरा, सफर ख़त्म करो।")
    assert ride.state is RideState.ENDED


# --- why a phrase was ignored: numbers in the log, never words -----------------------------------------------------------
async def test_every_utterance_leaves_a_line_saying_where_it_went_and_the_numbers_but_not_the_words(caplog):
    caplog.set_level(logging.INFO, logger="hera.ride")
    ride, say, _, _ = await ride_with(voice=ScriptedVoice({SAFE_HEARD: VoiceResult("you", 0.42)}))
    await say(SAFE_HEARD)  # her safe phrase, but her voice is too unlike her saved voice
    await say("भैया थोड़ा तेज़ चलिए")
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("heard:")]
    assert "route=sos_ignored speaker=you similarity=0.42" in lines[0] and "safe(words/sound)=100/100" in lines[0]
    assert "route=translated" in lines[1]
    assert not any(word in line for line in lines for word in ("साड़ी", "भैया", "तेज़"))


SAFE_HEARD = "माँ, कल नीली साड़ी धुलवा देना।"

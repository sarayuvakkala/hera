"""Two things a live test found: a question was taken for a destination (and answered with the fare), and Hera's own
Kannada coming back through the microphone, garbled by the speech-to-text, became a made-up driver sentence."""

import random

import pytest

from app import config
from app.destination import could_be_destination
from tests.test_ride import KN, HI, started, types


# --- is it a destination? ----------------------------------------------------------------------------------
@pytest.mark.parametrize("said", [
    "इंदिरानगर मेट्रो जाना है", "Indiranagar metro jaana hai", "मुझे एमजी रोड जाना है", "take me to Koramangala",
    "इंदिरानगर", "कोरमंगला जाना है, कितना लगेगा?", "Koramangala chalo bhaiya", "drop me at the airport",
])
def test_a_place_is_a_destination(said):
    assert could_be_destination(said) is True


@pytest.mark.parametrize("said", [
    "भैया, कितना टाइम लगेगा पहुँचने के लिए?", "भैया, कितना time लगेगा पहुँचने के लिए?", "how long will it take",
    "कितना लगेगा", "मीटर से चलिए", "kitne paise lagenge", "नमस्ते भैया", "क्या ट्रैफिक है?", "bhaiya", "is the traffic bad?",
    "मैंने पूछा कितना time लगेगा पहुँचने के लिए नहीं पैसे लगेंगे", "meter se chalo", "",
])
def test_a_question_a_price_remark_or_a_greeting_is_not_a_destination(said):
    assert could_be_destination(said) is False


async def test_a_question_about_time_is_translated_but_does_not_start_the_fare_quote():
    h = await started()
    events = await h.say("भैया, कितना time लगेगा पहुँचने के लिए?")
    assert types(events) == ["transcript", "play_audio"]  # said to the driver, nothing more
    assert h.ride.fare.stage == "none"


async def test_the_next_sentence_that_is_a_destination_still_starts_the_fare():
    h = await started()
    await h.say("भैया, कितना time लगेगा पहुँचने के लिए?")
    events = await h.say("Indiranagar metro jaana hai")
    assert "fare" in types(events) and h.ride.fare.stage == "quoted"


async def test_a_fixed_phrase_such_as_a_route_instruction_is_not_taken_for_a_destination():
    h = await started()
    events = await h.say("मेन रोड से चलिए")
    assert "fare" not in types(events) and h.ride.fare.stage == "none"


# --- Hera's own voice coming back through the microphone ---------------------------------------------------
KANNADA = "ಮೀಟರ್ ಪ್ರಕಾರ ಬಾಡಿಗೆ ಸುಮಾರು ₹126 ಆಗುತ್ತದೆ. ಸರಿಯೇ? ನಾನು ಬರಲು ಎಷ್ಟು ಸಮಯ ತೆಗೆದುಕೊಳ್ಳುತ್ತದೆ"


def garble(text, rate, seed):
    """What the speech-to-text makes of an echo: letters dropped or swapped."""
    rng = random.Random(seed)
    out = []
    for ch in text:
        r = rng.random()
        if r < rate * 0.4:
            continue
        out.append(rng.choice("ಕಗಚಜತದನಪಬಮಯರಲವಶಸಹಳ") if r < rate * 0.8 else ch)
    return "".join(out)


@pytest.mark.parametrize("seed", range(10))
async def test_a_garbled_echo_of_what_hera_just_said_is_dropped(seed):
    h = await started()
    h.ride._remember(KANNADA)  # Hera has just spoken this Kannada out loud
    calls = len(h.speech.translations)
    assert await h.say(garble(KANNADA, 0.3, seed), KN) == []
    assert len(h.speech.translations) == calls


@pytest.mark.parametrize("reply", [
    "ಸರಿ ಹೋಗ್ತೀನಿ", "ಇಲ್ಲಿಂದ ಮುಖ್ಯ ರಸ್ತೆಯಲ್ಲಿ ಹೋಗೋಣ", "ಇಪ್ಪತ್ತು ನಿಮಿಷ ಆಗುತ್ತೆ ಮೇಡಂ", "ಮೀಟರ್ ಹಾಕ್ತೀನಿ ಮೇಡಂ",
    "ನೂರಾ ಇಪ್ಪತ್ತು ರೂಪಾಯಿ ಆಗುತ್ತೆ", "ಟ್ರಾಫಿಕ್ ಜಾಸ್ತಿ ಇದೆ ಮೇಡಂ", "ಯಾವ ಕಡೆ ಹೋಗಬೇಕು ಮೇಡಂ",
])
async def test_a_real_driver_reply_is_never_mistaken_for_an_echo(reply):
    h = await started()
    h.ride._remember(KANNADA)
    assert types(await h.say(reply, KN)) == ["transcript", "play_audio"]


async def test_a_short_sentence_still_needs_an_exact_match_to_count_as_an_echo():
    h = await started()
    h.ride._remember("ಸರಿಯೇ?")
    assert len(KANNADA) > config.ECHO_NOISY_MIN_CHARS
    assert types(await h.say("ಸರಿ", KN)) == ["transcript", "play_audio"]  # not dropped as a loose echo of "ಸರಿಯೇ?"

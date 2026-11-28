"""The place she says now decides the fare: a real distance gives a real meter fare, and when the map cannot be
used the ride falls back to the demo route (₹126). Speech and the map are fakes."""

import asyncio

import pytest

from app import config
from app.fare import meter_fare
from app.phrases import SYSTEM_LINES
from app.places import PlacesUnavailable, Trip
from app.speech import SpeechError, Translation
from tests.test_ride import HI, KN, FakeSpeech, started, types

SAID = "इंदिरानगर मेट्रो जाना है"
ENGLISH = "I want to go to Indiranagar Metro"


class EnglishSpeech(FakeSpeech):
    """Like the real service, the Hindi becomes English when asked for English."""

    async def translate(self, text, source_lang, target_lang):
        if target_lang == "en-IN" and text == SAID:
            self.translations.append((text, source_lang, target_lang))
            return Translation(text, source_lang, target_lang, ENGLISH, "machine")
        if source_lang == "en-IN" and target_lang == KN and text.startswith("I need to go to "):
            self.translations.append((text, source_lang, target_lang))
            if getattr(self, "fail_sentence", False):
                raise SpeechError("provider_error", "down")
            place = text.removeprefix("I need to go to ").removesuffix(".")
            return Translation(text, source_lang, target_lang, f"ನಾನು {place}ಗೆ ಹೋಗಬೇಕು.", "machine")
        result = await super().translate(text, source_lang, target_lang)
        if result.kind == "machine":  # not the source words inside, so Hera's own voice is not mistaken for her echo
            return Translation(text, source_lang, target_lang, f"ಅನುವಾದ {len(self.translations)}", "machine")
        return result


    async def transliterate(self, text, source_lang, target_lang):
        return "indiranagar metro jaana hai" if text == SAID else text


class FakePlaces:
    def __init__(self, *answers):
        self.answers = list(answers)  # a Trip, None (not found) or an exception to raise
        self.asked: list[tuple[str, tuple]] = []

    async def trip(self, wordings, origin):
        self.asked.append((list(wordings), origin))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def trip(km=3.4, name="Indiranagar Metro Station"):
    return Trip(name, km, (12.9784, 77.6408))


async def ride_with(places):
    h = await started()
    h.speech = h.ride.speech = EnglishSpeech()
    h.ride.places = places
    return h


def fare_of(events):
    return next(e for e in events if e["type"] == "fare")


def prompt_of(events):
    return next(e for e in events if e["type"] == "ask_user")["prompt_text"]


async def test_the_fare_follows_the_real_distance():
    places = FakePlaces(trip(3.4))
    h = await ride_with(places)
    events = await h.say(SAID)
    assert fare_of(events)["meter"] == meter_fare(3.4) == 61  # 36 + 18 x 1.4 km
    assert (fare_of(events)["destination"], fare_of(events)["distance_km"]) == ("Indiranagar Metro Station", 3.4)
    assert places.asked[0][0] == [ENGLISH, "indiranagar metro jaana hai"]  # her words two ways, from where she is
    assert places.asked[0][1] == (12.9352, 77.6245)


async def test_a_longer_trip_costs_more_than_a_shorter_one():
    short = fare_of(await (await ride_with(FakePlaces(trip(2.0)))).say(SAID))["meter"]
    long = fare_of(await (await ride_with(FakePlaces(trip(11.5)))).say(SAID))["meter"]
    assert short == 36 and long == meter_fare(11.5) == 207
    assert short < long
    assert long != 126 and short != 126


async def test_the_place_and_distance_are_read_back_to_her():
    h = await ride_with(FakePlaces(trip(3.4)))
    prompt = prompt_of(await h.say(SAID))
    assert "Indiranagar Metro Station" in prompt and "3.4" in prompt and "₹61" in prompt
    assert h.ride.trip.destination == "Indiranagar Metro Station"


async def test_the_driver_hears_the_kannada_fare_for_the_real_amount():
    h = await ride_with(FakePlaces(trip(3.4)))
    await h.say(SAID)
    assert any(lang == KN and "₹61" in text for text, lang in h.speech.spoken)


async def test_the_fare_is_locked_at_a_drivers_price_below_the_real_meter():
    h = await ride_with(FakePlaces(trip(3.4)))
    await h.say(SAID)
    events = await h.say("ಅರವತ್ತು ರೂಪಾಯಿ ಆಗುತ್ತೆ 60", KN)
    assert fare_of(events)["state"] == "locked" and fare_of(events)["quoted"] == 60


async def test_a_driver_price_above_the_real_meter_is_a_dispute():
    h = await ride_with(FakePlaces(trip(3.4)))
    await h.say(SAID)
    events = await h.say("ನೂರ ಇಪ್ಪತ್ತು 120", KN)
    assert fare_of(events)["state"] == "disputed" and fare_of(events)["meter"] == 61


async def test_no_internet_uses_the_demo_route():
    h = await ride_with(FakePlaces(PlacesUnavailable("ConnectError")))
    events = await h.say(SAID)
    assert fare_of(events)["meter"] == 126
    assert h.ride.trip is None
    assert "₹126" in prompt_of(events) and "Indiranagar" not in prompt_of(events)


async def test_a_slow_map_uses_the_demo_route(monkeypatch):
    class Slow:
        async def trip(self, wordings, origin):
            await asyncio.sleep(5)

    monkeypatch.setattr(config, "PLACES_TOTAL_SECONDS", 0.05)
    h = await ride_with(Slow())
    assert fare_of(await h.say(SAID))["meter"] == 126


async def test_a_place_that_is_not_found_is_asked_for_again_with_no_fare():
    h = await ride_with(FakePlaces(None))
    events = await h.say(SAID)
    assert [e["type"] for e in events if e["type"] in ("fare", "ask_user")] == []
    assert h.ride.fare.stage == "none"
    assert (SYSTEM_LINES["destination_unclear"]["hi-IN"], HI) in h.speech.spoken


async def test_after_a_miss_she_can_say_it_again_and_get_the_real_fare():
    h = await ride_with(FakePlaces(None, trip(3.4)))
    await h.say(SAID)
    assert fare_of(await h.say(SAID))["meter"] == 61


async def test_after_two_misses_the_demo_route_is_used_so_she_is_never_stuck():
    h = await ride_with(FakePlaces(None))
    await h.say(SAID)
    assert fare_of(await h.say(SAID))["meter"] == 126


async def test_the_map_is_asked_only_when_the_words_could_be_a_destination():
    places = FakePlaces(trip())
    h = await ride_with(places)
    await h.say("भैया, कितना time लगेगा पहुँचने के लिए?")
    assert places.asked == []


async def test_without_a_finder_every_ride_uses_the_demo_route():
    h = await started()
    assert fare_of(await h.say(SAID))["meter"] == 126


async def test_if_the_translation_fails_her_words_in_english_letters_still_find_the_place():
    h = await ride_with(FakePlaces(trip()))

    async def broken(text, source, target):
        if target == "en-IN":
            raise SpeechError("provider_error", "down")
        return Translation(text, source, target, f"<{target}> {text}", "machine")

    h.speech.translate = broken
    assert fare_of(await h.say(SAID))["meter"] == meter_fare(3.4)


async def test_if_nothing_can_be_written_in_english_the_demo_route_is_used():
    h = await ride_with(FakePlaces(trip()))

    async def broken_translate(text, source, target):
        if target == "en-IN":
            raise SpeechError("provider_error", "down")
        return Translation(text, source, target, f"<{target}> {text}", "machine")

    async def broken_transliterate(text, source, target):
        raise SpeechError("provider_error", "down")

    h.speech.translate, h.speech.transliterate = broken_translate, broken_transliterate
    assert fare_of(await h.say(SAID))["meter"] == 126


async def test_the_demo_route_is_what_the_route_watch_still_follows():
    h = await ride_with(FakePlaces(trip(3.4)))
    await h.say(SAID)
    from app.mock_route import MOCK_ROUTE

    assert h.ride.route is MOCK_ROUTE


# --- what the driver hears -----------------------------------------------------------------------------------------
def driver_hears(h):
    return [text for text, lang in h.speech.spoken if lang == KN]


async def test_the_driver_hears_a_whole_sentence_built_around_the_place_not_a_translation_of_her_fragment():
    h = await ride_with(FakePlaces(trip(3.4)))
    events = await h.say("फोरम मॉल जाना है".replace("फोरम मॉल", "इंदिरानगर मेट्रो"))
    assert ("I need to go to Indiranagar Metro Station.", "en-IN", KN) in h.speech.translations
    assert "ನಾನು Indiranagar Metro Stationಗೆ ಹೋಗಬೇಕು." in driver_hears(h)
    said = next(e for e in events if e["type"] == "transcript")
    assert said["text"] == SAID and said["translation"].startswith("ನಾನು")  # her caption still shows what she said


async def test_if_the_sentence_cannot_be_made_the_plain_translation_is_used_and_the_fare_still_follows():
    h = await ride_with(FakePlaces(trip(3.4)))
    h.speech.fail_sentence = True
    events = await h.say(SAID)
    assert fare_of(events)["meter"] == 61
    assert not any(t.startswith("ನಾನು Indiranagar") for t in driver_hears(h))
    assert any(e["type"] == "transcript" and e["translation"] for e in events)


async def test_when_the_place_is_not_found_the_driver_hears_nothing_from_her_unclear_words():
    h = await ride_with(FakePlaces(None))
    events = await h.say(SAID)
    assert [e["type"] for e in events][0] == "transcript" and events[0]["translation"] is None
    assert driver_hears(h) == []  # only she is told to say it again
    assert (SYSTEM_LINES["destination_unclear"]["hi-IN"], HI) in h.speech.spoken


async def test_with_no_map_her_words_are_translated_as_they_were_before():
    h = await ride_with(FakePlaces(PlacesUnavailable("ConnectError")))
    await h.say(SAID)
    assert ("I need to go to Indiranagar Metro Station.", "en-IN", KN) not in h.speech.translations
    assert (SAID, HI, KN) in h.speech.translations


async def test_a_question_is_translated_as_said_and_the_map_is_not_used():
    places = FakePlaces(trip())
    h = await ride_with(places)
    await h.say("भैया, कितना time लगेगा पहुँचने के लिए?")
    assert places.asked == [] and not any(t.startswith("I need to go to") for t, _, _ in h.speech.translations)


# --- a wrong place can be corrected until the fare is locked ----------------------------------------------------------
SECOND = "कब्बन पार्क जाना है"


class TwoPlacesSpeech(EnglishSpeech):
    async def translate(self, text, source_lang, target_lang):
        if target_lang == "en-IN" and text == SECOND:
            self.translations.append((text, source_lang, target_lang))
            return Translation(text, source_lang, target_lang, "I want to go to Cubbon Park", "machine")
        return await super().translate(text, source_lang, target_lang)


async def quoted_for_the_first_place():
    h = await started()
    h.speech = h.ride.speech = TwoPlacesSpeech()
    h.ride.places = FakePlaces(trip(3.4, "Forum Mall"), trip(9.7, "Cubbon Park"))
    await h.say(SAID)
    assert h.ride.fare.stage == "quoted" and h.ride.trip.destination == "Forum Mall"
    return h


async def test_she_says_no_to_a_quote_for_a_place_from_the_map_and_is_asked_for_the_place_again():
    h = await quoted_for_the_first_place()
    events = await h.say("नहीं", HI)
    assert h.ride.fare.stage == "none" and h.ride.trip is None
    assert "fare_confirm" not in h.ride._pending
    assert (SYSTEM_LINES["destination_again"]["hi-IN"], HI) in h.speech.spoken
    assert all(e["type"] != "fare" for e in events)  # nothing is locked or quoted
    # ... and the place she says next gets its own quote
    second = await h.say(SECOND)
    assert fare_of(second)["meter"] == meter_fare(9.7) == 175
    assert "Cubbon Park" in prompt_of(second) and h.ride.trip.destination == "Cubbon Park"


async def test_naming_another_place_instead_is_a_correction_too():
    h = await quoted_for_the_first_place()
    events = await h.say(SECOND)
    assert fare_of(events)["meter"] == 175 and "Cubbon Park" in prompt_of(events)
    assert h.ride.fare.stage == "quoted" and h.ride._pending["fare_confirm"].confirmed == set()
    assert "ನಾನು Cubbon Parkಗೆ ಹೋಗಬೇಕು." in driver_hears(h)  # the driver hears the new place, then the new fare


async def test_a_no_from_the_driver_does_not_throw_the_place_away():
    h = await quoted_for_the_first_place()
    await h.say("ಇಲ್ಲ", KN)
    assert h.ride.fare.stage == "quoted" and h.ride.trip.destination == "Forum Mall"


async def test_once_the_fare_is_locked_the_place_cannot_be_changed():
    h = await quoted_for_the_first_place()
    await h.say("हाँ", HI)
    await h.say("ಹೌದು", KN)
    assert h.ride.fare.stage == "locked"
    events = await h.say(SECOND)
    assert all(e["type"] != "fare" for e in events) and h.ride.trip.destination == "Forum Mall"
    await h.say("नहीं", HI)
    assert h.ride.fare.stage == "locked"


async def test_a_no_to_the_demo_route_quote_works_as_before():
    h = await started()
    await h.say(SAID)
    assert h.ride.trip is None and h.ride.fare.stage == "quoted"
    await h.say("नहीं", HI)
    assert h.ride.fare.stage == "quoted"  # nothing to look up again: she just has not agreed yet


async def test_a_place_not_found_during_a_correction_asks_again_and_keeps_nothing_old():
    h = await started()
    h.speech = h.ride.speech = TwoPlacesSpeech()
    h.ride.places = FakePlaces(trip(3.4, "Forum Mall"), None)
    await h.say(SAID)
    events = await h.say(SECOND)
    assert h.ride.fare.stage == "none" and h.ride.trip is None
    assert all(e["type"] != "fare" for e in events)


async def test_the_fare_event_names_no_place_when_the_demo_route_is_used():
    h = await started()
    event = fare_of(await h.say(SAID))
    assert event["meter"] == 126 and event["destination"] is None and event["distance_km"] is None


async def test_the_place_stays_on_the_fare_event_when_it_is_disputed_and_locked():
    h = await ride_with(FakePlaces(trip(3.4)))
    await h.say(SAID)
    disputed = fare_of(await h.say("500 ರೂಪಾಯಿ ಆಗುತ್ತೆ ಮೇಡಂ.", KN))
    assert disputed["state"] == "disputed" and disputed["destination"] == "Indiranagar Metro Station" and disputed["distance_km"] == 3.4
    locked = fare_of(await h.say("मीटर से चलिए", HI))
    assert locked["state"] == "locked" and locked["destination"] == "Indiranagar Metro Station"

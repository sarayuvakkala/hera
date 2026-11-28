"""What a dry run on a real phone showed (29 Nov): "Hera cancel" scored her own voice 0.45-0.51 against a bar of 0.80, and her
4-word end phrase 0.50 against 0.75, so neither ever worked. Her 6-word safe phrase scored 0.71-0.74 against 0.60.

Now: saying the safe phrase AGAIN during the 20 s countdown cancels (same bar as raising it), and the end phrase has its
own bar of 0.60. The driver still can never cancel or end the ride."""

import pytest

from app import config
from app.ride import RideState, VoiceResult
from tests.test_ride import HI, KN, SAFE, ScriptedVoice, of_type, sos_states, started, trigger_sos


def her(similarity):
    return ScriptedVoice({SAFE: VoiceResult("you", similarity)})


async def alarm_after(h, seconds):
    await trigger_sos(h)
    h.clock.advance(seconds)


# --- cancel by the safe phrase again ---------------------------------------------------------------------------------
async def test_her_safe_phrase_again_in_her_voice_cancels_the_alarm():
    h = await started(voice=her(0.72))
    await alarm_after(h, 5)
    events = await h.say(SAFE)
    assert sos_states(events) == ["cancelled"]
    assert any(r.kind == "family_cancelled" for r in h.alerts.records)  # the family is told it was cancelled
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == []  # and the 112 message never goes


async def test_it_leaves_the_ride_screen_alone_the_cancel_is_a_log_entry_only():
    h = await started(voice=her(0.72))
    await alarm_after(h, 5)
    events = await h.say(SAFE)
    assert [e["type"] for e in events] == ["sos_state"]  # no transcript, no audio, nothing for the driver to see or hear
    assert h.speech.translations == []


async def test_the_same_phrase_heard_twice_straight_away_does_not_cancel_itself():
    h = await started(voice=her(0.72))
    await alarm_after(h, config.SOS_CANCEL_MIN_DELAY_SECONDS - 1)
    assert await h.say(SAFE) == []
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_exactly_at_the_delay_it_cancels():
    h = await started(voice=her(0.72))
    await alarm_after(h, config.SOS_CANCEL_MIN_DELAY_SECONDS)
    assert sos_states(await h.say(SAFE)) == ["cancelled"]


@pytest.mark.parametrize("voice", [
    VoiceResult("driver", 0.2),  # the driver
    VoiceResult("you", 0.55),  # below the bar for her own voice (0.60)
    VoiceResult("unknown", 0.5),  # could not tell
])
async def test_a_voice_that_is_not_hers_cannot_cancel_with_her_phrase(voice):
    h = await started(voice=ScriptedVoice({SAFE: voice}))
    await h.ride._trigger_sos("safe_phrase")  # the alarm is counting (raised by her, earlier)
    h.clock.advance(5)
    assert await h.say(SAFE, HI) == []
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_hera_help_during_the_countdown_does_not_cancel():
    h = await started(voice=her(0.72))
    await alarm_after(h, 5)
    assert await h.say("Hera help") == []
    h.clock.advance(30)
    assert sos_states(await h.ride.tick()) == ["simulated_112"]


async def test_after_the_112_message_has_gone_her_safe_phrase_raises_a_new_alarm_not_a_cancel():
    h = await started(voice=her(0.72))
    await alarm_after(h, 30)
    await h.ride.tick()
    events = await h.say(SAFE)
    assert sos_states(events) == ["alerting", "countdown"]


async def test_hera_cancel_still_works_when_her_voice_scores_high_enough():
    h = await started(voice=ScriptedVoice({"Hera cancel": VoiceResult("you", config.CANCEL_SIMILARITY_MIN)}))
    await trigger_sos(h)
    assert sos_states(await h.say("Hera cancel")) == ["cancelled"]


# --- the end phrase bar --------------------------------------------------------------------------------------------------
def test_the_bars_are_what_the_real_measurements_support():
    assert config.END_SIMILARITY_MIN == 0.60 <= config.SAFE_SIMILARITY_MIN
    assert config.END_SIMILARITY_MIN < config.WAKE_SIMILARITY_MIN  # the wake phrase keeps its own, stricter bar
    assert config.CANCEL_SIMILARITY_MIN == 0.80


async def test_the_wake_phrase_keeps_its_stricter_bar():
    from tests.test_end_phrase import END, with_end

    h = await with_end(voice=ScriptedVoice({END: VoiceResult("you", 0.65)}))
    await h.say(END)
    assert h.ride.state is RideState.ENDED  # 0.65 is enough to end a ride
    h2 = await started(voice=ScriptedVoice({"chalo meera ride shuru karo": VoiceResult("you", 0.65)}))
    h2.ride.state = RideState.IDLE
    await h2.say("chalo meera ride shuru karo")
    assert h2.ride.state is RideState.IDLE  # but 0.65 is not enough to start one

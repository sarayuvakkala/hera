"""The committed demo ride (demo/script.json) must follow the API contract, work with no keys and no audio,
and show exactly what the live backend does."""

import json
import re

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import config
from app.demo_script import SERVER_EVENT_MODELS, validate_demo_script
from app.fare import route_fare
from app.main import app
from app.mock_route import MOCK_ROUTE
from app.phrases import SYSTEM_LINES, render
from tests.test_ride import Harness, SAFE, trigger_sos

HI, KN = "hi-IN", "kn-IN"
SAFE_DEV = "अम्मा कल नीली साड़ी धुलवा देना"
SCRIPT_PATH = config.load_settings().demo_dir / "script.json"


@pytest.fixture(scope="module")
def data():
    return json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def entries(data):
    return data["events"]


def events_of(entries, type_=None, **fields):
    found = [e["event"] for e in entries if "event" in e]
    return [e for e in found if (type_ is None or e["type"] == type_) and all(e.get(k) == v for k, v in fields.items())]


def at_of(entries, type_, **fields):
    for entry in entries:
        event = entry.get("event")
        if event and event["type"] == type_ and all(event.get(k) == v for k, v in fields.items()):
            return entry["at"]
    raise AssertionError(f"no {type_} event with {fields}")


def captions(entries):
    return [e["caption"] for e in entries if "caption" in e]


# --- it follows the contract ----------------------------------------------------------------
def test_the_script_follows_the_contract(data):
    script = validate_demo_script(data)
    assert len(script.events) == len(data["events"]) > 0


def test_every_event_is_a_real_contract_event_with_exactly_the_fields_the_live_server_sends(entries):
    for event in events_of(entries):
        model = SERVER_EVENT_MODELS[event["type"]]
        model.model_validate(event)
        assert set(event) == set(model.model_fields), event["type"]


def test_every_entry_is_exactly_one_of_event_caption_or_summary(entries):
    for entry in entries:
        assert sum(k in entry for k in ("event", "caption", "summary")) == 1, entry
        assert set(entry) - {"at", "event", "caption", "summary"} == set()


def test_the_checker_rejects_a_script_that_breaks_the_contract(data):
    def broken(change):
        copy = json.loads(json.dumps(data))
        change(copy)
        with pytest.raises(ValidationError):
            validate_demo_script(copy)

    broken(lambda d: d["events"][0]["event"].update(state="exploding"))  # not a real sos state
    broken(lambda d: d["events"][0]["event"].pop("state"))  # a missing field
    broken(lambda d: d["events"][0]["event"].update(extra="field"))  # a field the live server never sends
    broken(lambda d: d["events"][0]["event"].update(type="made_up"))  # an unknown event
    broken(lambda d: d["events"][0].update(caption=d["events"][1]["caption"]))  # two kinds in one entry
    broken(lambda d: d["events"][0].pop("event"))  # none
    broken(lambda d: d["events"][0].update(at=-1))
    broken(lambda d: d["events"][1]["caption"].update(target="loudspeaker"))
    broken(lambda d: d.update(surprise=True))
    broken(lambda d: [e for e in d["events"] if "summary" in e][0]["summary"].update(duration_s="long"))


# --- text only, no keys ---------------------------------------------------------------------------
def test_the_script_is_text_only(data, entries):
    assert events_of(entries, "play_audio") == []  # sound is a caption for now
    for caption in captions(entries):
        assert caption["audio_url"] is None
    assert events_of(entries, "ask_user") and all(
        e["audio_b64"] is None and e["codec"] is None for e in events_of(entries, "ask_user")
    )
    assert "audio_b64" not in json.dumps([e for e in entries if "event" in e and e["event"]["type"] != "ask_user"])


def test_the_demo_endpoint_serves_the_script_with_no_keys_and_no_audio_files(monkeypatch):
    for name in ("SARVAM_API_KEY", "WISPR_API_KEY", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    body = TestClient(app).get("/demo/ride").json()
    assert body["audio_base_url"] == "/demo/audio"
    assert body["title"] == "Hera demo ride"
    # the player's shape: `events` holds only {at, event}; captions and the summary are served separately
    assert body["events"] and all(set(e) == {"at", "event"} for e in body["events"])
    assert body["captions"] and all({"at", "id", "text", "speaker"} <= set(c) for c in body["captions"])
    assert body["summary"]["fare_locked"] == 126 and "at" in body["summary"]
    # nothing is lost: put it back together and it is the file that was validated
    rebuilt = sorted(
        [*body["events"], *({"at": c["at"], "caption": {k: v for k, v in c.items() if k != "at"}} for c in body["captions"]),
         {"at": body["summary"]["at"], "summary": {k: v for k, v in body["summary"].items() if k != "at"}}],
        key=lambda e: e["at"],
    )
    original = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    assert rebuilt == sorted(original["events"], key=lambda e: e["at"])


def test_the_player_never_meets_an_entry_without_an_event(monkeypatch):
    body = TestClient(app).get("/demo/ride").json()
    assert all("event" in e and e["event"]["type"] for e in body["events"])  # what crashed the frontend


# --- it tells the whole story, in order -------------------------------------------------------------
def test_the_story_is_all_there_in_order(entries):
    beats = [
        at_of(entries, "sos_state", state="armed"),
        next(e["at"] for e in entries if "caption" in e and e["caption"]["text"] == SYSTEM_LINES["boarding"][KN]),
        at_of(entries, "transcript", speaker="you"),
        at_of(entries, "fare", state="quoted"),
        at_of(entries, "fare", state="locked"),
        at_of(entries, "transcript", speaker="driver"),
        at_of(entries, "route_alert", state="asking"),
        at_of(entries, "route_alert", state="ok"),
        at_of(entries, "sos_state", state="alerting"),
        at_of(entries, "sos_state", state="countdown"),
        at_of(entries, "sos_state", state="simulated_112"),
        next(e["at"] for e in entries if "summary" in e),
    ]
    assert beats == sorted(beats) and len(set(beats)) == len(beats)


def test_times_never_go_backwards_and_fit_the_duration(data, entries):
    times = [e["at"] for e in entries]
    assert times == sorted(times)
    assert data["duration_s"] >= times[-1]


def test_a_hindi_sentence_is_translated_to_kannada(entries):
    (hers,) = events_of(entries, "transcript", speaker="you")
    assert hers["lang"] == HI and re.search("[ऀ-ॿ]", hers["text"])
    assert re.search("[ಀ-೿]", hers["translation"])
    spoken = next(c for c in captions(entries) if c["id"] == hers["id"])
    assert spoken["text"] == hers["translation"] and (spoken["lang"], spoken["target"]) == (KN, "speaker")
    assert spoken["label"] == "Translated · AI voice"


def test_the_driver_is_translated_for_her_earphones(entries):
    (his,) = events_of(entries, "transcript", speaker="driver")
    assert his["lang"] == KN and re.search("[ಀ-೿]", his["text"])
    spoken = next(c for c in captions(entries) if c["id"] == his["id"])
    assert (spoken["text"], spoken["lang"], spoken["target"]) == (his["translation"], HI, "earphone")


def test_the_fare_is_the_meter_fare_for_the_demo_route_and_ends_the_same(entries):
    meter = route_fare(MOCK_ROUTE)
    assert meter == 126
    (quoted,) = events_of(entries, "fare", state="quoted")
    (locked,) = events_of(entries, "fare", state="locked")
    assert (quoted["meter"], quoted["quoted"]) == (meter, None) and (locked["meter"], locked["quoted"]) == (meter, None)
    (summary,) = [e["summary"] for e in entries if "summary" in e]
    assert summary["fare_locked"] == meter
    ended = [c for c in captions(entries) if "₹126" in c["text"] and c["speaker"] == "hera"]
    assert {c["lang"] for c in ended} == {HI, KN}


def test_the_demo_lines_are_the_ones_the_live_app_says(entries):
    texts = {c["text"] for c in captions(entries)}
    asks = [e["prompt_text"] for e in events_of(entries, "ask_user")]
    meter = route_fare(MOCK_ROUTE)
    assert SYSTEM_LINES["boarding"][KN] in texts
    assert render("fare_quote", KN, meter=meter) in texts
    assert SYSTEM_LINES["route_check_driver"][KN] in texts
    assert render("ride_ended", HI, amount=meter) in texts and render("ride_ended", KN, amount=meter) in texts
    assert asks == [render("fare_quote", HI, meter=meter), SYSTEM_LINES["route_check_rider"][HI]]


def test_the_detour_is_answered_in_time(entries):
    asked = at_of(entries, "route_alert", state="asking")
    ok = at_of(entries, "route_alert", state="ok")
    assert 0 < ok - asked <= config.ASK_TIMEOUT_SECONDS
    assert at_of(entries, "ask_user", id="q_6") > asked


# --- the silent alarm stays silent -----------------------------------------------------------------------
def test_the_silent_alarm_is_only_sos_log_events(entries):
    alerting = at_of(entries, "sos_state", state="alerting")
    fired = at_of(entries, "sos_state", state="simulated_112")
    assert at_of(entries, "sos_state", state="countdown") - alerting < 1
    between = [e for e in entries if alerting <= e["at"] <= fired]
    assert [e["event"]["type"] for e in between] == ["sos_state"] * 3  # nothing else shown or said
    assert all(e["event"]["state"] in ("alerting", "countdown", "simulated_112") for e in between)
    assert fired - alerting == config.SOS_CANCEL_WINDOW_SECONDS


def test_her_secret_words_never_appear_in_the_script(data):
    text = json.dumps(data, ensure_ascii=False).lower()
    for secret in (SAFE, SAFE_DEV, "hera help", "हेरा मदद", "hera cancel"):
        assert secret.lower() not in text


def test_the_alarm_is_not_a_conversation_the_driver_could_see(entries):
    alarm_start = at_of(entries, "sos_state", state="alerting")
    caption_times = [e["at"] for e in entries if "caption" in e]
    assert not any(alarm_start <= t < at_of(entries, "sos_state", state="simulated_112") for t in caption_times)


# --- ids and the summary ------------------------------------------------------------------------------------
def test_ids_are_unique_within_each_kind(entries):
    for ids in (
        [e["id"] for e in events_of(entries, "transcript")],
        [e["id"] for e in events_of(entries, "ask_user")],
        [c["id"] for c in captions(entries)],
    ):
        assert len(ids) == len(set(ids))


def test_the_summary_lists_what_the_live_ride_would_log(entries):
    (summary,) = [e["summary"] for e in entries if "summary" in e]
    kinds = [a["kind"] for a in summary["alerts"]]
    assert kinds == ["fare_locked", "route_alert", "route_ok", "sos", "simulated_112"]
    times = [a["ts"] for a in summary["alerts"]]
    assert times == sorted(times)
    assert times[kinds.index("sos")] == at_of(entries, "sos_state", state="alerting")
    assert times[kinds.index("simulated_112")] == at_of(entries, "sos_state", state="simulated_112")
    assert summary["duration_s"] <= [e["at"] for e in entries][-1]


# --- it matches what the real backend does -------------------------------------------------------------------------
def signature(event):
    kind = event["type"]
    if kind == "transcript":
        return (kind, event["speaker"], event["lang"])
    if kind == "fare":
        return (kind, event["state"], event["meter"], event["quoted"])
    if kind == "route_alert":
        return (kind, event["kind"], event["state"])
    if kind == "sos_state":
        return (kind, event["state"])
    return (kind,)


async def test_the_script_shows_exactly_what_the_live_ride_sends(entries):
    """Drive the real ride through the same steps and compare, event by event and caption by caption."""
    h = Harness()
    live: list[tuple] = []
    asks: list[str] = []
    spoken_labels: list[tuple] = []

    def take(events):
        for event in events:
            if event["type"] == "play_audio":  # the live server sends audio; the demo shows a caption
                live.append(("caption", event["label"], event["target"]))
            else:
                live.append(signature(event))
            if event["type"] == "ask_user":
                asks.append(event["prompt_text"])

    take(await h.ride.start())
    take(await h.say("इंदिरानगर मेट्रो जाना है"))  # her sentence: translated, then the fare is quoted
    take(await h.say("haan"))  # her yes: silent
    take(await h.say("ಹೌದು", KN))  # his yes: the fare locks
    take(await h.say("ಇಲ್ಲಿಂದ ಮುಖ್ಯ ರಸ್ತೆಯಲ್ಲಿ ಹೋಗೋಣ", KN))
    take(await h.ride.handle_simulate("detour"))
    take(await h.say("haan"))  # she says she is OK
    take(await trigger_sos(h))  # her safe phrase: silent
    h.clock.advance(config.SOS_CANCEL_WINDOW_SECONDS)
    take(await h.ride.tick())
    take(await h.say("chalo meera ride khatam"))

    script: list[tuple] = []
    for entry in entries:
        if "event" in entry:
            script.append(signature(entry["event"]))
        elif "caption" in entry:
            script.append(("caption", entry["caption"]["label"], entry["caption"]["target"]))
    assert script == live

    assert asks == [e["prompt_text"] for e in events_of(entries, "ask_user")]
    summary = h.ride.summary()
    (scripted,) = [e["summary"] for e in entries if "summary" in e]
    assert summary.fare_locked == scripted["fare_locked"]
    assert [a.kind for a in summary.alerts] == [a["kind"] for a in scripted["alerts"]]

    # every line Hera itself says in the script is one the live ride really said
    said = {text for text, _ in h.speech.spoken}
    for caption in captions(entries):
        if caption["speaker"] == "hera":
            assert caption["text"] in said, caption["text"]

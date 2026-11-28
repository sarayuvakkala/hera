"""Check a RUNNING Hera API the way a judge or the frontend would. Use it on the Docker container.

  python scripts/container_check.py http://localhost:8000
      No keys needed. Takes about 50 seconds: it leaves a detour question unanswered so the alarm
      escalates by itself, then waits for the simulated 112 message.

  SARVAM_API_KEY=... python scripts/container_check.py http://localhost:8000 --speech
      Needs the container to have been started WITH a Sarvam key (as an environment variable). It
      speaks her secret safe phrase through the real speech service and checks that the silent alarm
      goes off. Costs a few paise.

  SARVAM_API_KEY=... python scripts/container_check.py http://localhost:8000 --speaker
      Needs the container started WITH a Sarvam key and the speaker packages. Waits for the speaker
      model to finish downloading (health says "loaded"), enrols one synthetic voice from three clips,
      then checks that her voice raises the silent alarm and wakes Hera while a DIFFERENT voice saying
      the same words does neither. Costs a few paise.

  SARVAM_API_KEY=... python scripts/container_check.py http://localhost:8000 --clone
      Needs the container started WITH a Sarvam key. Enrols one synthetic voice, starts a ride with her
      consent and cloning sample, then checks that her sentence comes back in her cloned voice and a Kannada
      reply from the "driver" comes back in the neutral human-sounding voice (his voice is never cloned). Costs a few paise.

Prints PASS or FAIL for every check and exits with 1 if any failed. It never prints a key.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import sys
import time
from pathlib import Path

import httpx
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402

WAKE = "chalo meera ride shuru karo"
SAFE = "amma kal neeli saree dhulwa dena"
SAFE_SPOKEN = "अम्मा कल नीली साड़ी धुलवा देना"  # the same phrase, in Devanagari: also tests matching across scripts
BODY = {
    "language": "hi-IN", "contacts": [{"label": "Mom"}], "wake_text": WAKE, "safe_text": SAFE,
    "plate": "KA05AB1234", "origin": {"lat": 12.9352, "lng": 77.6245},
}
FORBIDDEN_DURING_ALARM = {"transcript", "play_audio", "ask_user", "fare", "chips"}


class Report:
    def __init__(self) -> None:
        self.failed = 0

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
        if not ok:
            self.failed += 1
        return ok


async def recv(ws, timeout: float) -> dict | None:
    try:
        return json.loads(await asyncio.wait_for(ws.recv(), timeout))
    except asyncio.TimeoutError:
        return None


async def collect(ws, seconds: float) -> list[dict]:
    """Everything the socket sends during the next `seconds`."""
    events, end = [], time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        event = await recv(ws, left)
        if event is not None:
            events.append(event)
    return events


async def wait_for_state(ws, state: str, timeout: float, seen: list[dict]) -> bool:
    end = time.monotonic() + timeout
    while (left := end - time.monotonic()) > 0:
        event = await recv(ws, left)
        if event is None:
            return False
        seen.append(event)
        if event["type"] == "sos_state" and event["state"] == state:
            return True
    return False


def start_ride(http: httpx.Client, report: Report) -> dict | None:
    response = http.post("/ride/start", json=BODY, timeout=30)
    ok = report.check("POST /ride/start", response.status_code == 200, f"HTTP {response.status_code}")
    return response.json() if ok else None


async def no_key_checks(base: str, report: Report) -> None:
    http = httpx.Client(base_url=base, timeout=10)

    print("Health and demo")
    health = http.get("/health")
    body = health.json() if health.status_code == 200 else {}
    report.check("GET /health", health.status_code == 200 and body.get("status") == "ok", f"HTTP {health.status_code}")
    report.check("no keys are reported as not set", body.get("providers", {}).get("sarvam") == "key_not_set"
                 and body.get("providers", {}).get("telegram") == "key_not_set", str(body.get("providers")))
    report.check("alerts run in mock mode", body.get("alerts_mode") == "mock", str(body.get("alerts_mode")))
    demo = http.get("/demo/ride")
    script = demo.json() if demo.status_code == 200 else {}
    # The script's timed entries are all server events; what Hera says is in "captions" and the end summary in "summary".
    kinds = {k for e in script.get("events", []) for k in ("event", "caption", "summary") if k in e}
    report.check("GET /demo/ride works without keys",
                 demo.status_code == 200 and kinds == {"event"} and bool(script.get("captions")) and bool(script.get("summary")),
                 f"{len(script.get('events', []))} entries, {len(script.get('captions', []))} captions")
    report.check("the demo ride is text only", not any(e.get("event", {}).get("type") == "play_audio" for e in script.get("events", [])))

    print("Setup endpoints with no key")
    enroll = http.post("/setup/enroll", files=[("clips", (f"c{i}.wav", b"x", "audio/wav")) for i in range(3)], data={"consent": "true"})
    # junk audio: with the speaker model not loaded, enrolment carries on without a voiceprint (200);
    # with it loaded, the junk is refused as unreadable (422). Either way no crash and no voiceprint.
    body = enroll.json()
    ok = (enroll.status_code == 200 and body == {"voiceprint": None, "voice_id": None, "cloning": "unavailable", "voice_sample": None}) or (
        enroll.status_code == 422 and body["detail"]["code"] == "bad_audio")
    report.check("/setup/enroll with junk audio gives no voiceprint and no crash", ok, f"HTTP {enroll.status_code}")
    files = [("wake", (f"w{i}.wav", b"x", "audio/wav")) for i in range(3)] + [("safe", (f"s{i}.wav", b"x", "audio/wav")) for i in range(3)]
    phrases = http.post("/setup/phrases", files=files)
    report.check("/setup/phrases answers key_not_set", phrases.status_code == 503
                 and phrases.json()["detail"]["code"] == "key_not_set", f"HTTP {phrases.status_code}")
    wake = http.post("/wake/check", json={"audio_b64": base64.b64encode(b"x").decode(), "wake_text": WAKE, "voiceprint": None})
    report.check("/wake/check answers key_not_set", wake.status_code == 503 and wake.json()["detail"]["code"] == "key_not_set",
                 f"HTTP {wake.status_code}")

    print("A ride over the WebSocket (no keys)")
    ride = start_ride(http, report)
    if ride is None:
        return
    report.check("no announcement without a speech key", ride["announcement"] is None)
    async with websockets.connect(ride["ws_url"]) as ws:
        first, second = await recv(ws, 5), await recv(ws, 5)
        report.check("the socket sends status, then 'armed'", (first or {}).get("type") == "status"
                     and second == {"type": "sos_state", "state": "armed"}, str(second))
        startup = await collect(ws, 1.0)
        report.check("without a speech key the ride says so, once (it cannot speak the announcement)",
                     [(e["type"], e.get("code")) for e in startup] == [("error", "key_not_set")], str(startup))
        await ws.send(json.dumps({"type": "mystery"}))
        report.check("a bad message gets an error", ((await recv(ws, 5)) or {}).get("code") == "unknown_type")

        await ws.send(json.dumps({"type": "simulate", "kind": "detour"}))
        asked = await collect(ws, 3)
        types = [e["type"] for e in asked]
        report.check("a simulated detour asks her quietly", types[:2] == ["route_alert", "ask_user"], str(types))
        report.check("without a speech key it still asks, as text", any(e["type"] == "ask_user" and e["audio_b64"] is None for e in asked))

        print("  ... waiting for the unanswered question to escalate (about 20 s) ...")
        seen: list[dict] = []
        escalated = await wait_for_state(ws, "countdown", config.ASK_TIMEOUT_SECONDS + 10, seen)
        report.check("no answer in 20 s raises the silent alarm", escalated, str([e.get("state") for e in seen]))
        report.check("the alarm showed only log events (nothing for the driver or the screen)",
                     not any(e["type"] in FORBIDDEN_DURING_ALARM for e in seen), str([e["type"] for e in seen]))
        print("  ... waiting for the simulated 112 message (about 20 s) ...")
        later: list[dict] = []
        fired = await wait_for_state(ws, "simulated_112", config.SOS_CANCEL_WINDOW_SECONDS + 10, later)
        report.check("20 s later the simulated 112 message is sent", fired)

    summary = http.post("/ride/end", json={"ride_id": ride["ride_id"]})
    kinds = [a["kind"] for a in summary.json().get("alerts", [])] if summary.status_code == 200 else []
    report.check("/ride/end gives the summary", summary.status_code == 200 and {"route_alert", "sos", "simulated_112"} <= set(kinds), str(kinds))
    report.check("the container survived all of it", http.get("/health").status_code == 200)


async def speech_checks(base: str, report: Report) -> None:
    from app.speech import SarvamClient

    key = os.getenv("SARVAM_API_KEY", "")
    if not key:
        report.check("SARVAM_API_KEY is set in this shell", False, "needed to make the spoken test audio")
        return
    http = httpx.Client(base_url=base, timeout=30)
    health = http.get("/health").json()
    if not report.check("the container has a speech key", health["providers"]["sarvam"] == "ok", str(health["providers"]["sarvam"])):
        return

    print("The silent safe phrase, spoken through the real speech service")
    client = SarvamClient(key)
    try:
        wav = await client.synthesize(SAFE_SPOKEN, "hi-IN", speaker=config.NEUTRAL_VOICES["hi-IN"], codec="wav", rate=16000)
    finally:
        await client.aclose()
    ride = start_ride(http, report)
    if ride is None:
        return
    report.check("the Kannada boarding announcement comes back with audio", bool(ride["announcement"] and ride["announcement"]["audio_b64"]))
    async with websockets.connect(ride["ws_url"]) as ws:
        await recv(ws, 5), await recv(ws, 5)  # status, armed
        await ws.send(json.dumps({"type": "utterance", "seq": 1, "ts": time.time(), "source": "vad",
                                  "audio_b64": base64.b64encode(wav).decode()}))
        seen: list[dict] = []
        alarm = await wait_for_state(ws, "countdown", 20, seen)
        report.check("her safe phrase (spoken in Devanagari) raises the alarm", alarm, str([e.get("state") or e["type"] for e in seen]))
        after = await collect(ws, 3)
        report.check("silent: nothing was translated, spoken or shown",
                     not any(e["type"] in FORBIDDEN_DURING_ALARM for e in seen + after),
                     str([e["type"] for e in seen + after]))
    http.post("/ride/end", json={"ride_id": ride["ride_id"]})


READING = ["मेरा नाम मीरा है और मैं बेंगलुरु में रहती हूँ", "आज मौसम बहुत अच्छा है और सड़क खाली है",
           "मुझे इंदिरानगर मेट्रो स्टेशन तक जाना है"]
SHE, OTHER = "ritu_hi_conversation", "rahul_hi_conversational"  # two different synthetic voices


async def speaker_checks(base: str, report: Report) -> None:
    from app.speech import SarvamClient

    key = os.getenv("SARVAM_API_KEY", "")
    if not key or not report.check("SARVAM_API_KEY is set in this shell", bool(key)):
        return
    http = httpx.Client(base_url=base, timeout=60)
    state = "?"
    began = time.time()
    while time.time() - began < 240:
        try:
            state = http.get("/health").json()["providers"]["speaker_model"]
        except httpx.TransportError:  # the container is still starting
            state = "not reachable yet"
        if state == "loaded":
            break
        time.sleep(3)
    if not report.check("the speaker model finishes loading (health says loaded)", state == "loaded",
                        f"{state} after {time.time() - began:.0f} s"):
        return

    client = SarvamClient(key)
    try:
        async def say(voice: str, text: str) -> bytes:
            return await client.synthesize(text, "hi-IN", speaker=voice, codec="wav", rate=16000)

        clips = [await say(SHE, t) for t in READING]
        enrol = http.post("/setup/enroll", data={"consent": "true"},
                          files=[("clips", (f"r{i}.wav", c, "audio/wav")) for i, c in enumerate(clips)])
        voiceprint = enrol.json().get("voiceprint") if enrol.status_code == 200 else None
        report.check("enrolling three clips returns a voiceprint", bool(voiceprint), f"HTTP {enrol.status_code}")
        if not voiceprint:
            return

        wake_phrase = "चलो मीरा राइड शुरू करो"
        for name, voice, should in (("her voice", SHE, True), ("a different voice", OTHER, False)):
            audio = await say(voice, wake_phrase)
            r = http.post("/wake/check", json={"audio_b64": base64.b64encode(audio).decode(),
                                               "wake_text": WAKE, "voiceprint": voiceprint}).json()
            report.check(f"wake phrase in {name}: {'wakes Hera' if should else 'does not wake Hera'}",
                         r.get("matched") is should and r.get("similarity") is not None,
                         f"similarity {r.get('similarity')}, text {r.get('text_score')}")

        for name, voice, should in (("her voice", SHE, True), ("a different voice", OTHER, False)):
            audio = await say(voice, SAFE_SPOKEN)
            ride = http.post("/ride/start", json={**BODY, "voiceprint": voiceprint}).json()
            async with websockets.connect(ride["ws_url"]) as ws:
                await recv(ws, 5), await recv(ws, 5)
                await ws.send(json.dumps({"type": "utterance", "seq": 1, "ts": time.time(), "source": "vad",
                                          "audio_b64": base64.b64encode(audio).decode()}))
                seen: list[dict] = []
                alarm = await wait_for_state(ws, "countdown", 12 if should else 8, seen)
            report.check(f"safe phrase in {name}: {'silent alarm' if should else 'no alarm'}", alarm is should,
                         str([e.get("state") or e["type"] for e in seen]))
            http.post("/ride/end", json={"ride_id": ride["ride_id"]})
    finally:
        await client.aclose()


async def clone_checks(base: str, report: Report) -> None:
    from app.speech import SarvamClient

    key = os.getenv("SARVAM_API_KEY", "")
    if not key or not report.check("SARVAM_API_KEY is set in this shell", bool(key)):
        return
    http = httpx.Client(base_url=base, timeout=60)
    client = SarvamClient(key)
    try:
        async def say(voice: str, text: str, lang: str = "hi-IN") -> bytes:
            return await client.synthesize(text, lang, speaker=voice, codec="wav", rate=16000)

        clips = [await say(SHE, t) for t in READING]
        enrol = http.post("/setup/enroll", data={"consent": "true"},
                          files=[("clips", (f"r{i}.wav", c, "audio/wav")) for i, c in enumerate(clips)]).json()
        report.check("enrolling gives a cloning sample and says cloning is ok",
                     enrol.get("cloning") == "ok" and bool(enrol.get("voice_sample")), str(enrol.get("cloning")))
        report.check("no voice is saved at the speech provider (voice_id stays null)", enrol.get("voice_id") is None)
        if not enrol.get("voice_sample"):
            return
        ride = http.post("/ride/start", json={**BODY, "voice_sample": enrol["voice_sample"], "clone_consent": True,
                                              "voiceprint": enrol.get("voiceprint")}).json()
        her = await say(SHE, "मुझे इंदिरानगर मेट्रो स्टेशन जाना है")
        driver = await say("chetan_kn_conversation", "ಮೀಟರ್ ಹಾಕಿ ಹೋಗೋಣ, ಒಂದು ನೂರ ಇಪ್ಪತ್ತಾರು ರೂಪಾಯಿ ಆಗುತ್ತೆ", "kn-IN")
        async with websockets.connect(ride["ws_url"]) as ws:
            await recv(ws, 5), await recv(ws, 5)
            for who, audio in (("her sentence", her), ("the driver's reply", driver)):
                began = time.time()
                await ws.send(json.dumps({"type": "utterance", "seq": 1 if who == "her sentence" else 2, "ts": time.time(),
                                          "source": "vad", "audio_b64": base64.b64encode(audio).decode()}))
                got = None
                while time.time() - began < 25 and got is None:
                    event = await recv(ws, 5)
                    if event and event["type"] == "play_audio" and event.get("label") == "Translated · AI voice":
                        got = event
                took = time.time() - began
                expected = "cloned" if who == "her sentence" else "neutral"  # the driver's voice is NEVER cloned
                report.check(f"{who} comes back labelled, in a {expected.upper()} voice",
                             bool(got) and got["voice"] == expected,
                             f"{took:.1f} s from speech to translated audio" + (f", voice {got['voice']}" if got else ", nothing came back"))
        http.post("/ride/end", json={"ride_id": ride["ride_id"]})
    finally:
        await client.aclose()


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base_url", help="for example http://localhost:8000")
    parser.add_argument("--speech", action="store_true", help="speak the safe phrase through the real speech service")
    parser.add_argument("--clone", action="store_true", help="check voice cloning with two synthetic voices")
    parser.add_argument("--speaker", action="store_true", help="check the real speaker model with two synthetic voices")
    args = parser.parse_args()
    report = Report()
    print(f"Checking {args.base_url}")
    await (clone_checks if args.clone else speaker_checks if args.speaker else speech_checks if args.speech else no_key_checks)(args.base_url.rstrip("/"), report)
    print(f"\n{'ALL CHECKS PASSED' if not report.failed else str(report.failed) + ' CHECK(S) FAILED'}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

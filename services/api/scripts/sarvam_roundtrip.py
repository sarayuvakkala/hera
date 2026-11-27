"""Smoke test for the Sarvam speech chain, with timings.

Hindi text -> Hindi speech (TTS) -> speech-to-text (auto-detect) -> translate to Kannada
-> Kannada speech (TTS). Uses clean synthetic audio, so it checks the plumbing and the
latency, NOT accuracy in a noisy auto. It costs a few paise per run.

Run from services/api:   python scripts/sarvam_roundtrip.py
The key is read from the SARVAM_API_KEY environment variable or the repo's .env file,
and is never printed.
"""

from __future__ import annotations

import base64
import os
import sys
import time
from pathlib import Path

import httpx

BASE = "https://api.sarvam.ai"
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / ".cache" / "roundtrip"

# Speaker names come from Sarvam's voice list and are unverified here: change if the API rejects them.
TTS_MODEL = "bulbul:v4-flash"
HINDI_SPEAKER = "simran_hi_assistant"
KANNADA_SPEAKER = "chetan_kn_conversation"
TRANSLATE_MODEL = "mayura:v1"

SENTENCES = [
    "इंदिरानगर मेट्रो जाना है",
    "यहाँ रोक दीजिए, मुझे उतरना है",
]


def load_key() -> str:
    key = os.getenv("SARVAM_API_KEY", "")
    env_file = ROOT / ".env"
    if not key and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("SARVAM_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    return key


def fail(step: str, response: httpx.Response) -> None:
    body = response.text[:400].replace("\n", " ")
    print(f"\n[{step}] HTTP {response.status_code}: {body}")
    if response.status_code in (401, 403):
        print("  -> the key was rejected. Check it in the Sarvam dashboard.")
    if response.status_code == 402:
        print("  -> out of credits.")
    sys.exit(1)


def tts(client: httpx.Client, text: str, lang: str, speaker: str, rate: int) -> bytes:
    r = client.post(
        f"{BASE}/text-to-speech",
        json={
            "text": text,
            "language_code": lang,
            "model": TTS_MODEL,
            "speaker": speaker,
            "speech_sample_rate": rate,
            "output_audio_codec": "wav",
        },
    )
    if r.status_code != 200:
        fail(f"text-to-speech {lang}", r)
    return base64.b64decode(r.json()["audios"][0])


def stt(client: httpx.Client, wav: bytes) -> dict:
    # No language_code: let Sarvam auto-detect, as Hera will.
    r = client.post(
        f"{BASE}/speech-to-text",
        files={"file": ("clip.wav", wav, "audio/wav")},
        data={"model": "saaras:v4", "mode": "transcribe"},
    )
    if r.status_code != 200:
        fail("speech-to-text", r)
    return r.json()


def translate(client: httpx.Client, text: str, source: str, target: str) -> str:
    r = client.post(
        f"{BASE}/translate",
        json={
            "input": text,
            "source_language_code": source,
            "target_language_code": target,
            "model": TRANSLATE_MODEL,
            "mode": "modern-colloquial",
        },
    )
    if r.status_code != 200:
        fail("translate", r)
    return r.json()["translated_text"]


def main() -> None:
    key = load_key()
    if not key:
        sys.exit("SARVAM_API_KEY not found (set it in the environment or the repo's .env).")

    OUT.mkdir(parents=True, exist_ok=True)
    totals: list[float] = []
    with httpx.Client(headers={"api-subscription-key": key}, timeout=30) as client:
        for i, sentence in enumerate(SENTENCES, 1):
            print(f"\n=== Sentence {i}: {sentence}")
            t0 = time.perf_counter()
            hindi_wav = tts(client, sentence, "hi-IN", HINDI_SPEAKER, 16000)
            t_make = time.perf_counter()

            heard = stt(client, hindi_wav)
            t_stt = time.perf_counter()
            transcript = heard.get("transcript", "")
            detected = heard.get("language_code")
            prob = heard.get("language_probability")
            print(f"heard: {transcript!r}  language={detected} probability={prob}")

            kannada = translate(client, transcript, detected or "hi-IN", "kn-IN")
            t_tr = time.perf_counter()
            print(f"kannada: {kannada}")

            kn_wav = tts(client, kannada, "kn-IN", KANNADA_SPEAKER, 22050)
            t_end = time.perf_counter()
            path = OUT / f"sentence{i}_kn.wav"
            path.write_bytes(kn_wav)

            chain = t_end - t_stt + (t_stt - t_make)  # STT + translate + TTS (excludes the setup TTS)
            totals.append(chain)
            print(
                f"timing (s): STT {t_stt - t_make:.2f} | translate {t_tr - t_stt:.2f} | "
                f"Kannada TTS {t_end - t_tr:.2f} | chain total {chain:.2f}"
            )
            print(f"saved: {path}")

    print(f"\nAverage chain time per sentence: {sum(totals) / len(totals):.2f}s (target: about 3s or less)")


if __name__ == "__main__":
    main()

"""Live check of the speech layer (app/speech.py) against real Sarvam, with timings.

For each Hindi sentence: make Hindi audio -> transcribe -> translate (fixed phrase or machine)
-> Kannada speech. Shows which path was used and how long each step took. Costs under Rs 1.

Run from services/api:   python scripts/speech_layer_check.py
Uses clean computer-made audio, so it checks the plumbing and speed, not accuracy in a noisy auto.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402
from app.speech import SpeechError, SpeechService  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / ".cache" / "speech_check"

SENTENCES = [
    ("fixed", "यहाँ रोक दीजिए, मुझे उतरना है"),
    ("fixed", "बाएं मुड़िए"),
    ("fixed", "मीटर से चलिए"),
    ("machine", "इंदिरानगर मेट्रो जाना है"),
    ("machine", "मुझे अगले सिग्नल के पास छोड़ दीजिए"),
]


def load_env_key() -> None:
    env_file = ROOT / ".env"
    if not os.getenv("SARVAM_API_KEY") and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("SARVAM_API_KEY="):
                os.environ["SARVAM_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")


async def main() -> None:
    load_env_key()
    settings = config.load_settings()
    if not settings.sarvam_api_key:
        sys.exit("SARVAM_API_KEY not found (environment or the repo's .env).")

    OUT.mkdir(parents=True, exist_ok=True)
    service = SpeechService.from_settings(
        config.Settings(**{**settings.__dict__, "cache_dir": OUT / "tts_cache"})
    )
    try:
        for i, (expected, sentence) in enumerate(SENTENCES, 1):
            print(f"\n=== {i}. {sentence}   (expect: {expected})")
            hindi = await service.client.synthesize(
                sentence, "hi-IN", speaker=config.NEUTRAL_VOICES["hi-IN"], codec="wav", rate=16000
            )

            t0 = time.perf_counter()
            heard = await service.transcribe(hindi)
            t1 = time.perf_counter()
            translation = await service.translate(heard.text, heard.language, "kn-IN")
            t2 = time.perf_counter()
            audio = await service.speak_translation(translation)
            t3 = time.perf_counter()

            path = OUT / f"{i}_{translation.kind}.mp3"
            path.write_bytes(audio.data)
            tag = f"{translation.kind}" + (f" [{translation.phrase_key}]" if translation.phrase_key else "")
            print(f"heard:   {heard.text!r} ({heard.language}, p={heard.probability})")
            print(f"kannada: {translation.text}   <- {tag}{' (UNVERIFIED)' if translation.verified is False else ''}")
            print(
                f"timing (s): STT {t1 - t0:.2f} | translate {t2 - t1:.2f} | Kannada TTS {t3 - t2:.2f} "
                f"| total {t3 - t0:.2f}"
            )

        print("\n--- cache check: speaking a fixed phrase twice ---")
        phrase = (await service.translate("बाएं मुड़िए", "hi-IN", "kn-IN"))
        for attempt in (1, 2):
            t = time.perf_counter()
            await service.speak_translation(phrase)
            print(f"  call {attempt}: {time.perf_counter() - t:.3f}s")
        print(f"\nAudio saved in {OUT}")
    except SpeechError as exc:
        print(f"\nStopped: {exc}")
    finally:
        await service.client.aclose()


if __name__ == "__main__":
    asyncio.run(main())

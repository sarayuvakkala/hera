"""Build the reference voices (other people's voiceprints) and measure how well the speaker check separates voices.

Run inside the speaker image, with the Sarvam key passed as an environment variable only:

    docker run --rm -e SARVAM_API_KEY -v "$PWD/services/api/app/data:/out" hera-api:speaker \
        python scripts/build_reference_voices.py --out /out/reference_voices.json

What it does
  1. Makes speech with several different Sarvam text-to-speech voices (the voice names are tried; ones the
     server does not know are skipped) saying six different sentences.
  2. Turns each recording into a voiceprint with the real model. ONLY these number vectors are written down:
     no audio, no text, nothing about a real person is kept.
  3. Measures: for each voice, treat three sentences as her "enrolment" (the rest of the voices are the
     references), then score her other sentences and everybody else's sentences with the real calibration.
     Prints the score ranges so the thresholds in config.py can be judged against real numbers.

HONEST LIMIT: these are synthetic voices in clean audio. A real woman on a phone in an auto will score lower
and more variably. Re-check on recordings made in a real auto before trusting the thresholds.
"""

import argparse
import asyncio
import base64
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402
from app.speaker import EcapaModel, build_voiceprint, calibrate, cosine, decode_wav, unit  # noqa: E402
from app.speech import SarvamClient, SpeechError  # noqa: E402

# Candidate Sarvam voices. Names the server rejects are skipped, so this list can be generous.
CANDIDATES = [  # one style per person (the same person in two styles would count as two voices)
    "aayan_hi_conversational", "amit_hi_conversational", "ashutosh_hi_conversational", "kabir_hi_conversational",
    "kavya_hi_conversational", "manan_hi_conversational", "rahul_hi_conversational", "sumit_hi_conversational",
    "aditya_hi_conversational", "anand_hi_news", "aparna_hi_customer", "ashok_hi_news", "ishita_hi_edtech",
    "kunal_hi_kids", "mahesh_hi_documentary", "mani_hi_conversational", "mohit_hi_conversational",
    "nachiket_hi_devotional", "priya_hi_recovery", "ratan_hi_customer_expressive", "rehan_hi_social",
    "ritu_hi_conversation", "roopa_hi_conversational", "sanchita_hi_assistant", "sarika_hi_conversation",
    "shalini_hi_companion", "shreya_hi_conversational", "shruti_hi_edtech", "shubh_hi_customer",
    "simran_hi_conversation", "suchitra_hi_ecomm", "suhani_hi_social", "sunny_hi_ads", "tarun_hi_conversational",
    "chaitra_hi_customer", "shilpa_hi_narration", "tanya_hi_narration", "aarti_hi_customer", "advait_hi_character",
    "aryaman_hi_ads", "chirag_hi_social", "girish_hi_devotional", "mukul_hi_ads", "suman_hi_companion",
    "vaibhav_hi_social", "vandana_hi_ecomm", "vipul_hi_social", "chetan_kn_conversation",
]
SENTENCES = [  # six different sentences, Hindi in Devanagari
    "मुझे इंदिरानगर मेट्रो स्टेशन जाना है",
    "आप यहाँ से दाएं मुड़ जाइए, फिर सीधे चलिए",
    "मीटर से चलिए, मैं पैसे दे दूँगी",
    "यहीं गाड़ी रोक दीजिए, बहुत धन्यवाद",
    "आज बहुत ट्रैफिक है, कितना समय लगेगा",
    "मैं सुरक्षित पहुँच गई हूँ, घर पर बता देना",
]
ENROL, TEST = SENTENCES[:3], SENTENCES[3:]


async def make_vectors(client: SarvamClient, model: EcapaModel) -> dict[str, list[np.ndarray]]:
    vectors: dict[str, list[np.ndarray]] = {}
    for voice in CANDIDATES:
        clips: list[np.ndarray] = []
        for sentence in SENTENCES:
            await asyncio.sleep(1.1)  # Sarvam allows 60 requests a minute
            try:
                wav = await client.synthesize(sentence, "hi-IN", speaker=voice, codec="wav", rate=16000)
            except SpeechError as exc:
                print(f"  skip {voice}: {exc.code}")
                break
            clips.append(model.embed(decode_wav(wav)))
        else:
            vectors[voice] = clips
            print(f"  ok   {voice}")
    return vectors


def evaluate(vectors: dict[str, list[np.ndarray]]) -> None:
    names = list(vectors)
    own, others, enrol_fail = [], [], []
    for her in names:
        refs = [unit(np.mean(vectors[n], axis=0)) for n in names if n != her]
        try:
            vp = build_voiceprint(config.SPEAKER_MODEL_ID, vectors[her][:3], refs)
        except Exception as exc:  # VoiceUnreliable
            enrol_fail.append((her, str(exc)))
            continue
        own += [calibrate(cosine(v, vp.embedding), vp.genuine, vp.impostor) for v in vectors[her][3:]]
        for n in names:
            if n != her:
                others += [calibrate(cosine(v, vp.embedding), vp.genuine, vp.impostor) for v in vectors[n][3:]]
    own, others = np.array(own), np.array(others)

    def pct(a, p):
        return float(np.percentile(a, p))

    print(f"\n{len(names)} voices, {len(own)} genuine and {len(others)} impostor scores, "
          f"{len(enrol_fail)} voices could not enrol: {enrol_fail[:3]}")
    print(f"her own voice : min {own.min():.2f}  p5 {pct(own, 5):.2f}  median {pct(own, 50):.2f}")
    print(f"other voices  : max {others.max():.2f}  p95 {pct(others, 95):.2f}  median {pct(others, 50):.2f}")
    for name, t in (("WAKE", config.WAKE_SIMILARITY_MIN), ("SAFE", config.SAFE_SIMILARITY_MIN),
                    ("CANCEL", config.CANCEL_SIMILARITY_MIN)):
        print(f"{name:6} {t:.2f}: she passes {np.mean(own >= t):6.1%}   a stranger passes {np.mean(others >= t):6.1%}")


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        sys.exit("SARVAM_API_KEY is not set (pass it as an environment variable).")

    model = EcapaModel.load(config.SPEAKER_MODEL_SOURCE, Path(os.getenv("HF_HOME", "/tmp")) / "speaker")
    client = SarvamClient(key)
    try:
        vectors = await make_vectors(client, model)
    finally:
        await client.aclose()
    if len(vectors) < 6:
        sys.exit(f"only {len(vectors)} voices worked: too few to calibrate against; nothing written")

    evaluate(vectors)
    voices = [{"emb": base64.b64encode(unit(np.mean(v, axis=0)).astype("<f4").tobytes()).decode()}
              for v in vectors.values()]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"model": config.SPEAKER_MODEL_ID, "source": "synthetic TTS voices",
                                    "voices": voices}), encoding="utf-8")
    print(f"\nwrote {len(voices)} reference voiceprints to {args.out} (numbers only: no audio, no text)")


if __name__ == "__main__":
    asyncio.run(main())

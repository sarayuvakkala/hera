#!/usr/bin/env node
/**
 * Make the demo ride's voice clips (run once, by a person with a Sarvam key; the clips are then committed).
 *
 *   cd apps/web && node --env-file=../../.env scripts/make-demo-audio.mjs [--her-recordings <dir>] [--clone-sample <file>] [--only t_4,q_1]
 *
 * --her-recordings <dir>: a real person's recordings of her lines, named <id>.<any audio type> (t_1.ogg,
 * t_3.m4a, ...), made with that person's consent. They are used as her first half (trimmed and set to the
 * same loudness as the other clips, needs ffmpeg), and all of them together are the sample her Kannada is
 * cloned from. Without it, her voice is a generated one.
 *
 * --clone-sample <file>: a longer recording of the same person (10-15 s of any speech is best; Sarvam takes up
 * to 15 s). Her Kannada is cloned from this instead of from the short line recordings.
 *
 * Every line of the demo is heard twice, like in a real ride:
 *   - Her lines: her Hindi first, then the same sentence in Kannada in HER voice. Her voice is a generated
 *     female Hindi voice, and the Kannada is made by Sarvam's voice cloning from her Hindi clip, so both
 *     halves are the same woman and the cloning step is real.
 *   - The driver's lines: his Kannada first, then Hindi in the app's translation voice. The driver's voice
 *     is never cloned (Hera's privacy rule).
 *   - Hera's own question, in Hera's voice.
 *
 * The key is read from the environment only. It is never printed, logged or written anywhere.
 * Writes public/demo-audio/<id>-orig.mp3 and <id>-trans.mp3 and prints each clip's size and length.
 */
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = "https://api.sarvam.ai";
const TTS_MODEL = "bulbul:v4-flash"; // same as services/api/app/config.py
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "demo-audio");

// Voices are tried in order; the first one Sarvam accepts is used.
const VOICES = {
  her: ["kavya_hi_conversational", "shreya_hi_conversational", "roopa_hi_conversational"],
  driver: ["chetan_kn_conversation"],
  appHindi: ["amit_hi_conversational"], // the server's translation voice for Hindi (config.TRANSLATION_VOICES)
  hera: ["simran_hi_assistant"], // the server's neutral Hindi voice (config.NEUTRAL_VOICES)
};

// Same lines as lib/ride/demo-script.ts (BUNDLED_DEMO).
const LINES = [
  { id: "t_1", who: "her", text: "इंदिरानगर मेट्रो जाना है", translation: "ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು" },
  { id: "t_2", who: "driver", text: "ಸರಿ, ಮೀಟರ್ ಹಾಕ್ತೀನಿ", translation: "ठीक है, मीटर से चलूँगा" },
  { id: "t_3", who: "her", text: "मेन रोड से चलिए", translation: "ಮೇನ್ ರೋಡ್‌ನಲ್ಲಿ ಹೋಗಿ" },
  { id: "t_4", who: "driver", text: "ಸರಿ ಮೇಡಂ, ಮೇನ್ ರೋಡಲ್ಲೇ ಹೋಗೋಣ", translation: "ठीक है मैडम, मेन रोड से ही चलते हैं" },
  { id: "q_1", who: "hera", text: "रास्ता बदल गया है। सब ठीक है?" },
];

const argAt = process.argv.indexOf("--her-recordings");
const HER_DIR = argAt > 0 ? process.argv[argAt + 1] : null;
const sampleAt = process.argv.indexOf("--clone-sample");
const SAMPLE_FILE = sampleAt > 0 ? process.argv[sampleAt + 1] : null;
const MAX_SAMPLE_S = 14.5; // Sarvam's limit is 15 s
const onlyAt = process.argv.indexOf("--only");
const ONLY = onlyAt > 0 ? new Set(process.argv[onlyAt + 1].split(",")) : null; // remake just these lines
const TMP = mkdtempSync(join(tmpdir(), "hera-demo-"));
const LOUDNESS = "loudnorm=I=-16:TP=-1.5:LRA=11"; // the generated clips sit at about -16 LUFS
const TRIM =
  "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse," +
  "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse";

function ffmpeg(args) {
  execFileSync("ffmpeg", ["-v", "error", "-y", ...args]);
}

/** Her recordings by line id, trimmed and at the demo's loudness: { t_1: { mp3, wav } }. */
function herRecordings() {
  if (!HER_DIR) return {};
  const out = {};
  for (const name of readdirSync(HER_DIR)) {
    const id = name.replace(/\.[^.]+$/, "");
    if (!LINES.some((l) => l.id === id && l.who === "her")) continue;
    const wav = join(TMP, `${id}.wav`);
    ffmpeg(["-i", join(HER_DIR, name), "-af", `${TRIM},${LOUDNESS}`, "-ac", "1", "-ar", "22050", wav]);
    const mp3 = join(TMP, `${id}.mp3`);
    ffmpeg(["-i", wav, "-c:a", "libmp3lame", "-b:a", "64k", mp3]);
    out[id] = { wav, mp3 };
  }
  return out;
}

/** Cloned speech can end with a pause copied from the sample: cut silence at both ends. */
function trimmed(mp3) {
  const src = join(TMP, "clone-in.mp3");
  const out = join(TMP, "clone-out.mp3");
  writeFileSync(src, mp3);
  ffmpeg(["-i", src, "-af", TRIM, "-c:a", "libmp3lame", "-b:a", "96k", out]);
  return readFileSync(out);
}

/** All of her recordings one after another, with a short pause: the sample her Kannada is cloned from. */
function cloneSample(recs) {
  if (SAMPLE_FILE) {
    const out = join(TMP, "sample.wav");
    ffmpeg(["-i", SAMPLE_FILE, "-af", `${TRIM},${LOUDNESS}`, "-t", String(MAX_SAMPLE_S), "-ac", "1", "-ar", "22050", out]);
    return readFileSync(out);
  }
  const wavs = Object.values(recs).map((r) => r.wav);
  if (wavs.length === 0) return null;
  const out = join(TMP, "sample.wav");
  const inputs = wavs.flatMap((w) => ["-i", w]);
  const pads = wavs.map((_, i) => `[${i}:a]apad=pad_dur=0.3[a${i}]`).join(";");
  const joined = wavs.map((_, i) => `[a${i}]`).join("");
  ffmpeg([...inputs, "-filter_complex", `${pads};${joined}concat=n=${wavs.length}:v=0:a=1`, "-ac", "1", "-ar", "22050", out]);
  return readFileSync(out);
}

const key = process.env.SARVAM_API_KEY?.trim();
if (!key) {
  console.error("SARVAM_API_KEY is not set. Put it in the repo's .env and run with --env-file=../../.env");
  process.exit(1);
}

async function call(path, init) {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...(init.headers ?? {}), "api-subscription-key": key },
    signal: AbortSignal.timeout(30_000),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    // Only the status and the provider's error code: never the request, the key or the headers.
    const code = body?.error?.code ?? body?.detail?.code ?? body?.error?.message ?? "";
    throw new Error(`${path} ${res.status} ${String(code).slice(0, 120)}`);
  }
  return body;
}

async function tts(text, lang, voices, codec) {
  let last;
  for (const speaker of voices) {
    try {
      const body = await call("/text-to-speech", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language_code: lang, model: TTS_MODEL, speaker, speech_sample_rate: 22050, output_audio_codec: codec }),
      });
      const audio = body.audios?.[0];
      if (!audio) throw new Error("no audio returned");
      return { bytes: Buffer.from(audio, "base64"), speaker };
    } catch (err) {
      last = err;
      console.warn(`  voice ${speaker} failed: ${err.message}`);
    }
  }
  throw last;
}

async function clone(text, lang, referenceWav) {
  const form = new FormData();
  form.append("ref_audio", new Blob([referenceWav], { type: "audio/wav" }), "reference.wav");
  form.append("text", text);
  form.append("language_code", lang);
  form.append("output_audio_codec", "mp3");
  form.append("remove_background_noise", "false");
  const body = await call("/voices/clone", { method: "POST", body: form });
  const audio = body.audio_b64 ?? body.audio;
  if (!audio) throw new Error("no audio returned");
  return Buffer.from(audio, "base64");
}

function seconds(file) {
  try {
    const out = execFileSync("afinfo", [file], { encoding: "utf8" });
    const m = out.match(/estimated duration: ([\d.]+)/);
    return m ? Number(m[1]).toFixed(2) : "?";
  } catch {
    return "?";
  }
}

function save(name, bytes) {
  const file = join(OUT, name);
  writeFileSync(file, bytes);
  console.log(`  ${name}  ${(bytes.length / 1024).toFixed(1)} KB  ${seconds(file)} s`);
}

mkdirSync(OUT, { recursive: true });
const recs = herRecordings();
const sample = cloneSample(recs);
if (HER_DIR) console.log(`her recordings: ${Object.keys(recs).join(", ") || "none found"}; clone sample ${sample ? `${seconds(join(TMP, "sample.wav"))} s${SAMPLE_FILE ? " (separate recording)" : " (her line recordings)"}` : "none"}`);
let failed = 0;
for (const line of LINES) {
  if (ONLY && !ONLY.has(line.id)) continue;
  console.log(`${line.id} (${line.who})`);
  try {
    if (line.who === "her" && sample) {
      if (!recs[line.id]) throw new Error(`no recording for ${line.id} in ${HER_DIR}`);
      save(`${line.id}-orig.mp3`, readFileSync(recs[line.id].mp3));
      save(`${line.id}-trans.mp3`, trimmed(await clone(line.translation, "kn-IN", sample)));
      console.log(`  her own recording, Kannada cloned from ${SAMPLE_FILE ? "the long sample" : "her line recordings"}`);
    } else if (line.who === "her") {
      const hindi = await tts(line.text, "hi-IN", VOICES.her, "mp3");
      save(`${line.id}-orig.mp3`, hindi.bytes);
      // The clone reference is a WAV of the same voice saying the same Hindi line.
      const ref = await tts(line.text, "hi-IN", [hindi.speaker], "wav");
      const tmp = join(tmpdir(), `hera-ref-${line.id}.wav`);
      writeFileSync(tmp, ref.bytes);
      save(`${line.id}-trans.mp3`, await clone(line.translation, "kn-IN", ref.bytes));
      rmSync(tmp, { force: true });
      console.log(`  her voice: ${hindi.speaker}, Kannada cloned from it`);
    } else if (line.who === "driver") {
      save(`${line.id}-orig.mp3`, (await tts(line.text, "kn-IN", VOICES.driver, "mp3")).bytes);
      save(`${line.id}-trans.mp3`, (await tts(line.translation, "hi-IN", VOICES.appHindi, "mp3")).bytes);
    } else {
      save(`${line.id}-orig.mp3`, (await tts(line.text, "hi-IN", VOICES.hera, "mp3")).bytes);
    }
  } catch (err) {
    failed += 1;
    console.error(`  FAILED: ${err.message}`);
  }
}
rmSync(TMP, { recursive: true, force: true });
if (failed) {
  console.error(`${failed} line(s) failed. The demo plays a chime instead for those.`);
  process.exit(1);
}
console.log(`Done: clips in ${OUT}`);

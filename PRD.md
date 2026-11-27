# Hera — Product Requirements Document

**Hackathon:** India Runs on Voice (Scaler × Wispr Flow) · **Track:** Everyday access
**Team:** Sarayu (backend, voice AI, safety, deploy, submission) · Deepak (frontend)
**Status:** build spec for Round 2. Source of truth for both of us. Change the API contract (section 9) only after agreeing in chat.

---

## 1. Summary

**Hera** is a hands-free, voice-first ride companion for women riding autos alone in a city whose language they don't speak. It is a mobile-sized website, deployed, controlled only by the passenger's voice.

> Driver speaks Kannada. She hears Hindi. Both hear each other in the other person's own voice, the fare is agreed before the ride, and one everyday sentence from her silently alerts her family and 112.

| | |
|---|---|
| Round 1 (Activities 1–3) | closes **29 Nov, 11:59 pm IST** per the public page. Check your dashboard for the exact due date |
| Round 2 build | single submission by **30 Nov, 11:59 pm IST**. Our own target: **done 28 Nov ~6 pm** |
| Shortlist | 2 Dec |
| Finale | 13 Dec, on campus |

**Rules to remember (from hackathon page and Round 2 brief):** voice must be the main way in; built hands-free with Wispr Flow; any editor or AI tool is allowed; team of up to 3, **locked after the first submission** (so Deepak must be on the team before Sarayu submits anything); one submission only.

---

## 2. Problem

A woman taking an auto alone in a city whose language she doesn't speak loses her two basic safety tools: talking and calling for help. She can't confirm the route, question a detour or settle a fare without it turning into a fight. When something feels wrong, today's SOS tools make her unlock her phone and tap through English menus in front of the driver.

Evidence (all 2023–2026 sources; check originals before quoting in the deck):

- 84% of women's trips in Indian cities are by public transport, intermediate transport (autos, e-rickshaws) or on foot — [World Bank via Zee5](https://zee5.com/articles/more-women-walk-to-work-compared-to-men-in-india-world-bank-report).
- 40% of urban women feel unsafe; public transport and night are the worst; only about 1 in 3 report harassment — [NARI 2025 via FPJ](https://www.freepressjournal.in/amp/india/nari-2025-report-40-women-feel-unsafe-in-cities-only-one-in-3-report-harassment).
- Women in Mumbai spend about 21% more on transport than men — [Feminism in India](https://feminisminindia.com/2026/02/18/the-last-mile-home-nights-shifts-and-the-crisis-of-urban-mobility/).
- Fewer than 1% of public service vehicles have the mandated GPS tracker and panic button — [ThePrint](https://theprint.in/judiciary/less-than-1-public-vehicles-have-trackers-panic-buttons-sc-says-no-fitness-certificate-without-them/2930433/).
- Bengaluru police's women's safety app got under 1 lakh downloads and most calls were tests — [Stylecraze](https://www.stylecraze.com/trending/government-launches-app-to-ensure-the-safety-of-women) (secondary source).
- Only about 45% of Bengaluru residents have Kannada as their mother tongue (Census 2011) — [Deccan Herald](https://www.deccanherald.com/opinion/the-world-s-here-in-bengaluru-1031000.html).
- Bengaluru has about 3.8 lakh autorickshaws (March 2026) — [News Karnataka](https://newskarnataka.com/karnataka/bengaluru-vehicle-count-crosses-1-2-crore-congestion-worsens/10042026/).
- Jan 2025: a woman jumped out of a moving Namma Yatri auto in Bengaluru when the driver went off-route — [Deccan Herald](https://www.deccanherald.com/india/karnataka/bengaluru/bengaluru-woman-jumps-out-of-moving-autorickshaw-to-save-herself-from-drunk-namma-yatri-driver-3340220).
- 47% of Indians surveyed had experienced or knew someone hit by an AI voice-clone scam — [McAfee via Zee Business](https://zeebiz.com/technology/news-almost-half-of-indians-experience-ai-enabled-fake-voice-scams-83-victims-lost-money-mcafee-survey-232990). This is why our voice-cloning safeguards (section 7) matter.

**Honest gap:** no statistic directly measures "language barrier × women's safety in autos". The link is built from incident reports plus the datasets above. Say so in the deck.

---

## 3. Users and languages

| Who | Details |
|---|---|
| **Passenger (the user)** | Woman riding an auto alone, speaks Hindi, English or Hinglish, with North Indian, Bengali or Malayali accents. Phone in hand or bag, sometimes earphones. Only she controls Hera, by voice. |
| **Driver** | Bengaluru auto driver, speaks Kannada mixed with Hindi and English words ("left-u", "signal-alli right"), can't read English, installs nothing, never touches the phone. Hears Hera through her phone speaker. |
| **Family contacts** | Two people who receive trip share and alerts. |
| **112 dispatcher** | Receives the automated message. **Simulated only** in this build; we never call real 112. |

Prototype languages: Hindi (`hi-IN`), English (`en-IN`), Kannada (`kn-IN`), set in one config so Tamil and Telugu can be added later.

---

## 4. Goals and non-goals

**Goals (Round 2 must-have):** wake phrase starts the ride; hands-free hi⇄kn translation; fare lock; route watch via simulate buttons; silent safe-phrase SOS with alerts; deployed; one-command Docker start.

**Time-boxed, with fallbacks:** speaker verification (fallback: route by language), voice cloning (fallback: neutral Bulbul voice), QR scan (fallback: spoken or typed plate).

**Only if time:** complaint draft; Wispr Flow API adapter (only if access is approved).

**Non-goals:** native apps; real 112 integration; aggregator (Namma Yatri, Uber) integration; real SMS; languages beyond hi/en/kn; user accounts or a database.

---

## 5. Voice flow (functional requirements)

All thresholds live in one config (`services/api/app/config.py`) and are mirrored in `apps/web/lib/contract.ts`.

### Thresholds

| Name | Value | Meaning |
|---|---|---|
| `WAKE_SIMILARITY_MIN` | 0.75 | voice match needed to accept her wake phrase |
| `SAFE_SIMILARITY_MIN` | 0.60 | looser, so a stressed whisper still triggers SOS |
| `CANCEL_SIMILARITY_MIN` | 0.80 | strict, so the driver's voice can never cancel an alert |
| `UNCLEAR_BAND` | 0.60–0.75 | speaker unclear → fall back on language, then ask her |
| `PHRASE_MATCH_MIN` | 80 | fuzzy match score (80% of words) for wake and safe phrases |
| `TURN_END_SILENCE_MS` | 800 | silence that ends a turn |
| `MIN_SPEECH_MS` | 500 | ignore sounds shorter than this |
| `DETOUR_DISTANCE_M` / `DETOUR_SECONDS` | 300 / 60 | off-route trigger |
| `LONG_STOP_SECONDS` | 180 | stopped-too-long trigger |
| `ASK_TIMEOUT_SECONDS` | 20 | no answer to "Sab theek hai?" → treat as not OK |
| `SOS_CANCEL_WINDOW_SECONDS` | 20 | family alerted first; 112 message after this unless she cancels |
| `CLONE_TIMEOUT_SECONDS` | 3 | cloned audio slower than this → use neutral voice |
| Fare | ₹36 first 2 km, ₹18/km after | **verify against current Bengaluru tariff**. 7 km mock route = ₹126 |

> **Calibration warning:** these similarity numbers are our starting points, not tested values. Raw ECAPA cosine scores for the same speaker are typically much lower than 0.75 (SpeechBrain's own example decision threshold is about 0.25, verify). Sarayu maps raw cosine to a 0–1 calibrated score using her own recordings (genuine scores from her clips vs. impostor scores from reference clips: `calibrated = clamp((cos − impostor_mean) / (genuine_mean − impostor_mean), 0, 1)`) and tunes the thresholds in a real auto.

### The 7 steps

1. **Setup (once).** She says her language aloud and enters two contacts (typed or dictated). After a consent tick she reads three sentences (about 20 s). The voiceprint and cloning sample stay **on her device**. She then records two personal phrases, three times each: a **wake phrase** (e.g. "Chalo Meera") and a **secret safe phrase** that sounds like everyday talk (e.g. "Amma, main dus minute mein pahunch jaungi"). Reject phrases under three words or too similar to each other.

2. **Start ride.** She says her wake phrase; accepted only if her voice matches (≥ `WAKE_SIMILARITY_MIN`). **One trigger starts everything:** the camera opens to scan the auto's QR card (or she speaks the plate), Hera reads it back ("KA 05 AB 1234, sahi hai?"), shares the trip, starts listening, and announces in a neutral Kannada voice: *"Namaskara, ee ride family jote share aagide, live track aagutte."* (**have a Kannada speaker check this line**).

3. **Destination and fare.** She says "Indiranagar metro jaana hai." Hera plays the Kannada in her cloned voice, computes the meter fare from the mock route, and tells each person in their own language: "Meter fare about ₹126. OK?" Accept haan, yes, OK, haudu, sari. Both yes → show a **"Fare locked ₹126"** card. If the driver quotes more ("200 aagutte"), offer her buttons: Accept ₹200 / Use meter / End ride.

4. **Hands-free conversation.** Hera listens continuously; a turn ends after `TURN_END_SILENCE_MS` of silence. Her voice: label **"You"**, play the Kannada aloud in her cloned voice. Another voice speaking Kannada: label **"Driver"**, play the Hindi to her in his cloned voice, through earphones if connected. There is also a **"Hold to talk"** fallback button.

5. **Route watch.** Demo buttons **"Simulate detour"** and **"Simulate long stop"**. Trigger when over `DETOUR_DISTANCE_M` off route for `DETOUR_SECONDS`, or stopped over `LONG_STOP_SECONDS`. The phone vibrates and Hera quietly asks her: "Raasta badal gaya hai. Sab theek hai?" The **neutral** voice tells the driver aloud in Kannada: *"Route badalagide, dayavittu main road ge banni."* "Nahi" or `ASK_TIMEOUT_SECONDS` of silence → step 6.

6. **Silent SOS.** If speech matches her safe phrase (≥ `PHRASE_MATCH_MIN`, voice ≥ `SAFE_SIMILARITY_MIN`) or she says "Hera help": **the screen must NOT change.** Immediately send the family alert (live location, plate, route) and start recording. After `SOS_CANCEL_WINDOW_SECONDS`, unless her verified voice (≥ `CANCEL_SIMILARITY_MIN`) says "Hera cancel", play the **simulated 112 message** in Kannada, Hindi, then English: *"Automated alert from Hera on behalf of Riya. Woman in danger in auto KA 05 AB 1234 near Hebbal flyover, heading north. She speaks Hindi."* The driver's voice can never cancel.

7. **End ride.** Wake phrase plus "ride khatam": speak the fare in both languages, then ask "Kuch report karna hai?" If she describes an incident, draft a Kannada and English complaint with time, plate, route, fare and her words (**only if time**).

---

## 6. Error handling

| Situation | Behaviour |
|---|---|
| **Noise** | Noise suppression on; ignore sounds under `MIN_SPEECH_MS`, music and horns. Low transcription confidence → say "Phir se boliye" or "Matte heli" to that person. After two failures, show Kannada phrase chips (Stop here, Left, Right, How much?). |
| **Who spoke** | Similarity in `UNCLEAR_BAND` → fall back on language (Hindi = her, Kannada = driver); still unclear → quietly ask her "Ye aapne bola?". If voices overlap, translate nothing and say "Ek ek karke boliye". |
| **Accents** | Rely on auto language detection; read back destination, plate and fare for a yes/no. |
| **Mixed languages** | Accept code-mixed speech; never translate place names, numbers or common English words (metro, signal). |
| **Misheard destination** | Show the top three matches; she picks one by voice ("pehla", "doosra", "teesra"). |
| **Unclear yes/no** | Ask once more, then fail safe: fare stays unlocked, a safety check counts as "not OK". |
| **Cloning too slow or driver opts out** | If cloned audio takes longer than `CLONE_TIMEOUT_SECONDS`, or the driver says "no voice copy", use the neutral Bulbul voice. |
| **No network** | Queue alerts; show "alert queued". (Real SMS fallback is a production item.) |
| **Own voice echoed by speaker** | Echo cancellation on; backend drops an utterance that fuzzy-matches the last audio Hera played (≥ 90). |
| **No API keys (judges' machines)** | App still starts and shows the main screen; banner "Voice AI key not set — demo mode"; **Demo ride** button plays a scripted ride from committed assets (see section 10b). |

---

## 7. Voice and safety rules (non-negotiable)

1. Cloned voices are used **only** for the conversation (steps 3 and 4). Boarding announcement, route-watch prompt and 112 message always use the **neutral, labelled app voice**.
2. **Never store driver audio.** It is cloned for one sentence, then dropped.
3. Her voiceprint and cloning sample stay on her device (IndexedDB) and are sent per request. We keep no database.
4. Recordings are kept **only after an SOS** (for the alert), never during a normal ride.
5. Every translated sentence plays after a short chime and shows a **"Translated · AI voice"** label. India's amended IT Rules (in force 20 Feb 2026) require prominent labelling of AI-generated audio on platforms — [Business Today](https://www.businesstoday.in/technology/story/govt-tightens-rules-on-ai-generated-content-mandates-labels-and-faster-takedowns-515505-2026-02-10). We follow the spirit even though they target platforms.
6. Cloned audio plays only through her phone speaker or earphones during the ride. It is **never** sent to calls or contacts.
7. Driver opt-out ("no voice copy") switches him to the neutral voice.
8. **Never place a real 112 call.** 112 is always simulated; real contacts only receive alerts through Telegram.
9. Cloning requires consent. Sarvam: "Voice cloning requires consent." The consent tick in setup is mandatory.

---

## 8. Tech stack

### Frontend (Deepak) — `apps/web`
- **Next.js (App Router) + TypeScript (strict) + Tailwind CSS.** Not a bare `create-next-app`: it must be our own code.
- **Mobile frame:** content max-width 430 px, centred, with a phone-frame look on desktop; mobile-first, large text, high contrast, one-handed.
- **Mic capture:** `getUserMedia` with echoCancellation and noiseSuppression on. Silero VAD in the browser (`@ricky0123/vad-web`) gives 16 kHz mono speech segments; encode to 16-bit WAV and send base64.
- **Map strip:** Leaflet + OpenStreetMap tiles. **QR scan:** `@zxing/browser`. **Playback:** Web Audio queue.
- **Deploy:** Vercel (HTTPS needed for the mic; `localhost` counts as secure for Docker).
- **Docker:** `apps/web/Dockerfile` (Next.js standalone output, Node 20, port 3000).

### Backend (Sarayu) — `services/api`
- **Python 3.11 + FastAPI + WebSocket + pydantic.**
- **Speech AI, Sarvam** (base URL `https://api.sarvam.ai`, header `api-subscription-key`; keys stay on the server):
  | Job | Endpoint and model | Notes (verified in docs, 27 Nov) |
  |---|---|---|
  | Speech-to-text | `POST /speech-to-text`, multipart, model `saaras:v4`, `mode=transcribe` or `codemix` | 30 s max per request; 16 kHz mono recommended; omit `language_code` (or `unknown`) to auto-detect; returns `transcript`, `language_code`, `language_probability`. A realtime WebSocket (`/speech-to-text-realtime/ws`) exists; we use REST per VAD segment for simplicity |
  | Translation | `POST /translate`, model `mayura:v1` | fields `input`, `source_language_code`, `target_language_code`, `mode`; max 1,000 chars; Python SDK reads `translated_text` |
  | Neutral TTS | `POST /text-to-speech`, model `bulbul:v4-flash` | returns `audios[0]` base64; Kannada voices include `chetan_kn_conversation`, `chaitra_kn_conversation`; Hindi e.g. `simran_hi_assistant`. **Verify voice names.** `output_audio_codec` can be `opus` (needed for Telegram voice) |
  | Voice cloning (beta) | `POST /voices/create` (multipart: `file`, `name`, `language`) → `voice_id`; then `POST /voices/clone` with `voice_id` or `ref_audio`, `text`, `language_code` | Kannada and Hindi supported; **cross-lingual** supported; reference clip 10–15 s recommended, inline `ref_audio` max 15 s; 1,000 chars per generate. Exact `ref_audio` encoding was not stated, so test it first |
  - Cost (pay-as-you-go): STT ₹0.49/min; translate ₹2 per 1k chars; Bulbul v4-flash ₹2 per 1k chars; cloning ₹2 per 1k chars. Signup gives ₹100 credits. Rate limits: 60 requests/min on REST endpoints.
- **Wispr Flow API (our Wispr-in-the-app path), behind `STT_PROVIDER`:** invite-only; contact `enterprise@wisprflow.ai`. Server-side call: `POST https://platform-api.wisprflow.ai/api/v1/dash/api` with `Authorization: Bearer <WISPR_API_KEY>`, body `audio` (base64, 16 kHz WAV, max 25 MB or 6 min) and `language` (e.g. `["hi","en"]`, a list of several codes keeps auto-detection; a list of one forces that language). Response has `text` and `detected_language`. Docs do **not** name Hindi, Kannada, Tamil or Telugu, so ask Wispr before relying on it. Warm-up: `GET .../warmup_dash`.
- **Speaker verification:** SpeechBrain ECAPA (`speechbrain/spkrec-ecapa-voxceleb`), CPU torch. Model downloads at startup; **if the download or load fails, the backend still starts with language routing.**
- **Phrase matching:** `rapidfuzz` (`token_set_ratio`).
- **Alerts: Telegram Bot API** (free, no KYC or DLT, works in India). `sendMessage`, `sendLocation` with `live_period`, and `sendVoice` (OGG Opus) for the recording and the spoken 112 message. `ALERTS_MODE=mock|telegram`; `mock` is the default and needs no keys. For production, use MSG91 or Exotel SMS after DLT registration.
- **Deploy:** Docker on Hugging Face Spaces (free CPU), CPU-only torch. Warm the Space before demos.
- **No database.** Ride state lives in memory per ride.

### Wispr Flow for building (both of us)
We dictate every prompt, spec, PR description and commit message with the Wispr Flow desktop app. Commit trailer: `Dictated-with: Wispr Flow`. Each of us keeps `docs/wispr-log-<name>.md` with short entries and Flow-history screenshots in `docs/wispr-proof/`. **Never put keys, phone numbers or Telegram chat IDs in logs or screenshots.** Check the "How your submission is evaluated" panel in Round 2 for any exact proof requirement.

---

## 9. API contract (the seam between Deepak and Sarayu)

Sarayu owns this section. Deepak mirrors it in `apps/web/lib/contract.ts`; Sarayu mirrors it in `services/api/app/models.py`. Binary audio is always base64 in JSON. Audio sent to the server: **16 kHz mono 16-bit WAV**. Audio returned: `codec` is `"wav"` or `"mp3"`.

### REST

| Method and path | Purpose |
|---|---|
| `GET /health` | provider status (works with no keys) |
| `POST /setup/enroll` | 3 reading clips → voiceprint and cloned `voice_id` |
| `POST /setup/phrases` | 3 wake and 3 safe-phrase clips → stored texts |
| `POST /wake/check` | idle-state check: is this audio her wake phrase? |
| `POST /ride/start` | create a ride, get the WebSocket URL |
| `POST /ride/end` | end ride, get the summary |
| `POST /ride/complaint` | draft a complaint (only if time) |
| `GET /demo/ride` | scripted demo ride, no keys needed |

```jsonc
// GET /health → 200
{
  "status": "ok",
  "alerts_mode": "mock",
  "stt_provider": "sarvam",
  "providers": {
    "sarvam": "key_not_set",        // "ok" | "key_not_set" | "error"
    "wispr": "key_not_set",
    "telegram": "key_not_set",
    "speaker_model": "fallback"     // "loaded" | "fallback"
  }
}

// POST /setup/enroll   (multipart: clips[]=3 wav files, consent=true)
→ { "voiceprint": "<base64 embedding or null>", "voice_id": "svc-... or null", "cloning": "ok|unavailable" }

// POST /setup/phrases  (multipart: wake[]=3 wav, safe[]=3 wav, voiceprint=<b64>)
→ { "accepted": true, "wake_text": "chalo meera", "safe_text": "amma main dus minute mein pahunch jaungi", "reason": null }
// accepted=false, reason: "too_short" | "too_similar" | "not_consistent"

// POST /wake/check    (JSON)
{ "audio_b64": "...", "wake_text": "chalo meera", "voiceprint": "<b64 or null>" }
→ { "matched": true, "similarity": 0.81, "text_score": 92 }

// POST /ride/start   (JSON)
{
  "language": "hi-IN",
  "contacts": [ { "label": "Mom" }, { "label": "Priya" } ],
  "wake_text": "chalo meera", "safe_text": "amma main dus minute...",
  "voiceprint": "<b64 or null>", "voice_id": "svc-... or null",
  "plate": "KA05AB1234",
  "origin": { "lat": 12.9784, "lng": 77.6408 },
  "driver_language": "kn-IN"
}
→ { "ride_id": "r_123", "ws_url": "wss://.../ws/ride?ride_id=r_123", "announcement": { "audio_b64": "...", "codec": "mp3", "voice": "neutral", "label": "Hera" } }

// POST /ride/end  { "ride_id": "r_123" }
→ { "fare_locked": 126, "duration_s": 1260, "alerts": [ { "ts": 1730000000, "kind": "route_alert", "detail": "..." } ] }

// POST /ride/complaint  { "ride_id": "r_123", "text": "..." }
→ { "kannada": "...", "english": "..." }
```

### WebSocket `/ws/ride?ride_id=...`

**Client → server**

```jsonc
{ "type": "utterance", "seq": 12, "ts": 1730000000.12, "source": "vad", "audio_b64": "..." }   // source: "vad" | "hold"
{ "type": "location",  "lat": 12.9784, "lng": 77.6408, "ts": 1730000000.5 }
{ "type": "simulate",  "kind": "detour" }                // "detour" | "long_stop"
{ "type": "ping" }
```

**Server → client**

```jsonc
{ "type": "transcript", "id": "t_1", "speaker": "you", "text": "इंदिरानगर मेट्रो जाना है", "translation": "ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು", "lang": "hi-IN", "ts": 1730000001.0 }
// speaker: "you" | "driver" | "unknown"

{ "type": "play_audio", "id": "t_1", "audio_b64": "...", "codec": "mp3", "voice": "cloned", "label": "Translated · AI voice", "target": "speaker" }
// voice: "cloned" | "neutral"; target: "speaker" | "earphone"

{ "type": "fare", "state": "quoted", "meter": 126, "quoted": null }          // state: "quoted" | "locked" | "disputed"
{ "type": "fare", "state": "disputed", "meter": 126, "quoted": 200 }

{ "type": "route_alert", "kind": "detour", "state": "asking" }               // kind: "detour"|"long_stop"; state: "asking"|"ok"|"escalating"
{ "type": "ask_user", "id": "q_1", "prompt_text": "Raasta badal gaya hai. Sab theek hai?", "audio_b64": "...", "codec": "mp3" }
{ "type": "chips", "items": [ { "label": "Stop here", "kannada_audio_b64": "...", "codec": "mp3" } ] }

{ "type": "sos_state", "state": "armed" }
// state: "armed" | "alerting" | "countdown" | "simulated_112" | "cancelled"
// !! Frontend must NEVER render sos_state on the Ride screen. Log it for the Alert log screen only.

{ "type": "status", "providers": { "sarvam": "ok" } }
{ "type": "error", "code": "stt_failed", "message": "..." }
```

**Rules:** the server handles `utterance` in this order: (1) drop if it echoes Hera's last playback, (2) SOS check (safe phrase or "Hera help"), (3) cancel check if an SOS countdown is running, (4) wake and end-ride phrases, (5) yes/no answers when a question is pending, (6) normal translation. Every step is silent toward the driver.

---

## 10. Work split and timeline

**Finish by tomorrow (28 Nov) ~6 pm.** Must-have: wake phrase starts ride, hi⇄kn hands-free translation, fare lock, route watch via simulate buttons, silent safe-phrase SOS → Telegram alerts and simulated 112, deployed.

**File ownership: we never edit the same file.**
- **Deepak owns** `apps/web/**` (including its Dockerfile and `apps/web/lib/contract.ts`) and `docs/wispr-log-deepak.md`.
- **Sarayu owns** `services/api/**` (including its Dockerfile and `app/models.py`), all root files (`docker-compose.yml`, `.env.example`, `README.md`, `PRD.md`), `demo/`, `deck/`, `docs/` except Deepak's log, and `docs/wispr-log-sarayu.md`.

| Block | Deepak — frontend | Sarayu — backend, voice AI, safety, deploy, submission |
|---|---|---|
| **Tonight, 27 Nov** | Next.js scaffold, mobile frame, design tokens, all 4 screens on mock data, deploy skeleton to Vercel | Freeze this contract; FastAPI scaffold with `/health` live on HF Spaces; Sarvam STT → translate → TTS round trip; Telegram bot created; **email Wispr for API access** |
| **Tomorrow morning** | Mic capture and VAD turns, WebSocket client, transcript bubbles, audio playback queue, map and simulate buttons, fare card | Ride state machine over WebSocket; wake and safe-phrase matching; fare and route-deviation engine; SOS escalation to Telegram and simulated 112 audio |
| **Tomorrow afternoon** | SOS-safe UI (no visible change), Alert log, fallback chips, hold-to-talk, QR scan, Summary | Speaker verification (time-box 2 h, else language routing); voice cloning (time-box 1.5 h, else Bulbul); integration with Deepak; thresholds tuned on recorded auto noise |
| **Tomorrow 4–6 pm** | Final polish; `apps/web` Dockerfile verified; Vercel deploy; test on both phones over HTTPS; screen recordings for the video | `docker compose up` from a fresh clone with **no `.env`** shows the main screen on :3000; demo-ride assets committed; HF deploy; video on YouTube; pitch deck PDF; submission |
| **Both, always** | Dictate every prompt, spec and commit message with Wispr Flow; keep your own log | same |

---

## 10b. Submission checklist (Round 2: one submission, by 30 Nov, 11:59 pm IST)

Owner: Sarayu. Deepak supplies screen recordings.

**1. Code on GitHub**
- [ ] Public repository, we can open it.
- [ ] Root `docker-compose.yml`: one command (`docker compose up`) starts everything.
- [ ] Port `3000:3000` shows **Hera's main screen**, not a default server page.
- [ ] App starts and shows the main screen **with no secret keys and no `.env` file**. Missing keys → "key not set" messages, never a crash.
- [ ] `.env.example` with placeholder values only. Real keys are never committed (`.gitignore` covers `.env`).
- [ ] At least 300 lines of our own code, written during the hackathon (no lightly edited template).
- [ ] Demo ride works with zero keys (see below).
- [ ] Docker image builds reliably: CPU-only torch; speaker model downloaded at startup with a safe fallback.

**2. Demo video on YouTube** (public or unlisted, **3 minutes or less**, shows the product working)
- [ ] Shot list: wake phrase → fare lock → hands-free hi⇄kn conversation → simulated detour → silent safe phrase → Telegram alert and 112 message arriving on a second phone.

**3. Pitch deck (PDF)**: judges read the **text**, not the pictures, so write key points as text. Four sections:
- [ ] **Problem and solution:** who has the problem and how Hera solves it (section 2 and 5).
- [ ] **Who it is for:** users and how many (estimates: about 75 lakh of Bengaluru's roughly 1.4 crore people don't have Kannada as mother tongue; about 12 lakh women if a third struggle; plus Chennai, Hyderabad, Mumbai, Pune; 3.8 lakh Bengaluru auto drivers also benefit). Label these as estimates.
- [ ] **What it depends on, and what happens if costs rise or a service stops:**
  | Dependency | Role | If it gets costly or stops |
  |---|---|---|
  | Sarvam AI | STT, translation, TTS, cloning | Bhashini APIs; AI4Bharat open models (IndicConformer for STT, IndicF5 for cloning); neutral voice only |
  | Wispr Flow API | speech-to-text for her Hindi and English | switch `STT_PROVIDER` to Sarvam |
  | SpeechBrain ECAPA | recognise her voice | route by language |
  | Telegram Bot API | free alerts | MSG91 or Exotel SMS after DLT registration |
  | Vercel, Hugging Face Spaces | hosting | any container host |
  | Cost per ride (our estimate, to measure) | about ₹5–10, from the Sarvam prices above | cache fixed phrases, use neutral voice for short lines |
- [ ] **Launch plan:** first users through women's hostels, nursing colleges and IT-office night-shift groups in Bengaluru; partner with auto unions (Hera protects drivers from false complaints too); then Namma Yatri / ONDC; then other cities.

**4. Live link (optional, small bonus, no penalty if missing).** Vercel + Hugging Face Spaces. We host it ourselves.

**Demo ride (no keys).** `GET /demo/ride` returns a scripted ride (transcripts, translations, fare card, detour, SOS log) with small pre-generated mp3s committed in `demo/audio/`. Sarayu generates these once with Sarvam. The frontend's **Demo ride** button plays it, so judges see the full flow without any key.

---

## 11. Success metrics

**Pilot targets (from Activity 3):** 500 women, 3 months, Bengaluru.

| Metric | Target |
|---|---|
| Alert sent from the safe phrase | under 5 s (baseline of about 30 s for unlock-and-tap SOS is an estimate; we will measure it) |
| Safe phrase detected in a moving auto | at least 95% of tests |
| False 112 alerts | fewer than 1 per 1,000 rides |
| Rides ending at the locked meter fare | at least 80% |
| Women who feel safe taking an auto at night | +20 percentage points |
| Still using Hera for most auto rides after 8 weeks | at least 40% |

**Round 2 demo acceptance (must pass on a real phone over HTTPS, and on judges' `docker compose up`):**
1. Wake phrase starts a ride (or the Demo ride button, with no keys).
2. A Hindi sentence is heard in Kannada, and a Kannada reply is heard in Hindi, within about 3 s each.
3. Fare locks at the meter amount; a higher quote shows the three buttons.
4. "Simulate detour" triggers the quiet question to her and the Kannada request to the driver.
5. The safe phrase sends a Telegram alert **with no visible change on the Ride screen**.
6. After 20 s the simulated 112 message plays in Kannada, Hindi and English; "Hera cancel" in her voice stops it.

---

## 12. Risks and open questions

| Risk | Handling |
|---|---|
| **Main risk: Hera misses an alarm** in a loud auto, a whisper or no signal, and she waits for help that isn't coming | Test detection in a real auto; alert family first; be explicit that Hera raises an alert but can't make police arrive faster |
| **Wispr API access** is invite-only and its docs don't name Hindi or Kannada | Email `enterprise@wisprflow.ai` and ask on the Discord tonight; keep `STT_PROVIDER=sarvam` as the default |
| **Team lock:** the team is locked after the first submission, including Round 1 | Confirm Deepak is on the team in the dashboard **before** Sarayu submits Activities 1–3 |
| **Round 2 problem statement fit** | Sarayu checks Hera against the live statement tonight |
| **Voice-clone misuse** | Section 7 safeguards; cloned voice never leaves the phone speaker |
| **Driver voice cloning from short sentences** gives poor quality | Neutral voice fallback after 3 s |
| **Sarvam credits:** ₹100 free on signup is only about 10–20 test rides | Cache fixed phrases by hash; use neutral voice during development; a second verified account if needed |
| **Sarvam latency** on STT → translate → TTS | Keep sentences short; measure; stream if time |
| **Telegram needs family to have started the bot**; real product needs SMS | State it in the deck; env-configured chat IDs for the demo |
| **HF Space cold start** | Warm it before the demo and the video |
| **VAD assets in Next.js** (`vad-web` needs its onnx and wasm files served) | Deepak time-boxes 1 h, then falls back to hold-to-talk with MediaRecorder |
| **Docker image size and build time** (torch) | CPU-only wheels; model downloaded at runtime, not baked in |
| **Timeline of about 1.5 days** | Cut list in section 4 |
| **To verify before submission** | Kannada lines (native speaker), Bengaluru tariff, Sarvam voice names, `ref_audio` encoding, all stats against originals |

---

## 13. Demo script (2 minutes)

1. A teammate (Hindi speaker) says her wake phrase; Hera opens the scan, reads back the plate, announces in Kannada that the ride is shared. Second phone shows "trip shared".
2. She says "Indiranagar metro jaana hai". The "driver" (Kannada speaker) hears it in Kannada **in her voice**; Hera says "Meter fare about ₹126, OK?"; both agree; "Fare locked ₹126".
3. Short conversation both ways: "main road se chalo" / "sari, hogtini". Each hears the other in their own language and the other's voice.
4. Press **Simulate detour**: her phone vibrates, Hera quietly asks "Sab theek hai?"; the driver hears the Kannada request to return to the route.
5. She says her safe phrase in normal conversation. **The screen doesn't change.** The second phone buzzes with a Telegram alert, location and recording.
6. After 20 s the simulated 112 message plays in three languages. She says "Hera cancel" in a second run to show it stops, and the driver trying to cancel does not work.
7. One-line close: "Voice is the only channel that reaches her, the driver and the dispatcher."

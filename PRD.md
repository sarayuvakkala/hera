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

**Time-boxed, with fallbacks:** speaker verification (fallback: route by language), voice cloning (fallback: neutral Bulbul voice), plate by camera (fallback: spoken or typed plate).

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
| `CANCEL_SIMILARITY_MIN` | 0.80 | strict, for the two-word "Hera cancel" (a real phone test scored her own voice 0.45-0.51 on it, so it rarely works: see below) |
| `END_SIMILARITY_MIN` | 0.60 | her own end-of-ride phrase (a real test scored it 0.50 against the old bar of 0.75); the wake phrase keeps 0.75 |
| `SOS_CANCEL_MIN_DELAY_SECONDS` | 3 | cancelling by saying the safe phrase again is ignored in the first seconds, so one phrase heard twice cannot cancel itself |
| `UNCLEAR_BAND` | 0.60–0.75 | speaker unclear → fall back on language, then ask her |
| `PHRASE_MATCH_MIN` | 80 | % of the phrase's words that must be heard, in order, for wake and safe phrases |
| `PHRASE_MIN_WORDS` | 3 | shortest wake or safe phrase allowed |
| `PHRASE_SPAN_SLACK` | 2 | the phrase's words must fall within (phrase length + 2) spoken words |
| `TURN_END_SILENCE_MS` | 800 | silence that ends a turn |
| `MIN_SPEECH_MS` | 500 | ignore sounds shorter than this |
| `DETOUR_DISTANCE_M` / `DETOUR_SECONDS` | 300 / 60 | off-route trigger |
| `LONG_STOP_SECONDS` | 180 | stopped-too-long trigger |
| `STOP_RADIUS_M` | 30 | GPS jitter inside this radius still counts as standing still |
| `ARRIVED_RADIUS_M` | 100 | within this of the route's end the ride has arrived: no more route alerts |
| `ALERT_COOLDOWN_SECONDS` | 120 | after she says she's OK, stay quiet this long, then count again |
| Detour "back on route" line | 80% of `DETOUR_DISTANCE_M` (240 m) | hovering near the limit doesn't reset the timer |
| `ASK_TIMEOUT_SECONDS` | 20 | no answer to "Sab theek hai?" → treat as not OK |
| `SOS_CANCEL_WINDOW_SECONDS` | 20 | family alerted first; 112 message after this unless she cancels |
| `CLONE_TIMEOUT_SECONDS` | 3 | cloned audio slower than this → use neutral voice |
| Fare | ₹36 first 2 km, ₹18/km after | **verify against current Bengaluru tariff**. 7 km mock route = ₹126 |

> **Calibration warning:** these similarity numbers are our starting points, not tested values. Raw ECAPA cosine scores for the same speaker are typically much lower than 0.75 (SpeechBrain's own example decision threshold is about 0.25, verify). Sarayu maps raw cosine to a 0–1 calibrated score using her own recordings (genuine scores from her clips vs. impostor scores from reference clips: `calibrated = clamp((cos − impostor_mean) / (genuine_mean − impostor_mean), 0, 1)`) and tunes the thresholds in a real auto.

### The 7 steps

1. **Setup (once).** She says her language aloud and enters two contacts (typed or dictated). After a consent tick she reads three sentences (about 20 s). The voiceprint and cloning sample stay **on her device**. She then records two personal phrases, three times each: a **wake phrase** (e.g. "Chalo Meera, ride shuru karo") and a **secret safe phrase** that sounds natural but is **distinctive** (e.g. "Amma, kal neeli saree dhulwa dena"). Setup rejects a phrase that is: under three words; not the same across her three recordings; too alike the other phrase; a built-in command (Hera help, Hera cancel, a yes/no word); or too much like **everyday speech**. That last rule matters: a natural sentence such as "main das minute mein pahunch jaungi" (I'll be there in ten minutes) matches 6 of the 7 words of an obvious safe phrase, which is enough for the 80% rule, so it would raise a silent alarm whenever she said it normally. How matching works: at least 80% of the phrase's words, in order, within a short window (so one word like "Amma" never matches), compared by sound so a phrase recorded in Devanagari still matches English letters and the reverse.

2. **Start ride.** She says her wake phrase; accepted only if her voice matches (≥ `WAKE_SIMILARITY_MIN`). **One trigger starts everything:** she gives the auto's number plate in whichever of three ways suits her: **the in-app camera** pointed at the back plate (read on her phone), **saying it out loud**, or **typing or dictating it**. There is no QR scan: most autos have no QR card that carries the plate (decided 28 Nov), Hera reads it back ("KA 05 AB 1234, sahi hai?"), shares the trip, starts listening, and announces in a neutral Kannada voice: *"Namaskara, ee ride family jote share aagide, live track aagutte."* (**have a Kannada speaker check this line**).

3. **Destination and fare.** She says "Indiranagar metro jaana hai." Hera plays the Kannada in her cloned voice, computes the meter fare from the mock route, and tells each person in their own language: "Meter fare about ₹126. OK?" Accept haan, yes, OK, haudu, sari. Both yes → show a **"Fare locked ₹126"** card. If the driver quotes more ("200 aagutte"), offer her buttons: Accept ₹200 / Use meter / End ride.

4. **Hands-free conversation.** Hera listens continuously; a turn ends after `TURN_END_SILENCE_MS` of silence. Her voice: label **"You"**, play the Kannada aloud in her cloned voice. Another voice speaking Kannada: label **"Driver"**, play the Hindi to her in a natural, human-sounding app voice (**his voice is never cloned**), through earphones if connected. There is also a **"Hold to talk"** fallback button.

5. **Route watch.** Demo buttons **"Simulate detour"** and **"Simulate long stop"**. Trigger when over `DETOUR_DISTANCE_M` off route for `DETOUR_SECONDS`, or stopped over `LONG_STOP_SECONDS`. The phone vibrates and Hera quietly asks her: "Raasta badal gaya hai. Sab theek hai?" The **neutral** voice tells the driver aloud in Kannada: *"Route badalagide, dayavittu main road ge banni."* "Nahi" or `ASK_TIMEOUT_SECONDS` of silence → step 6.

6. **Silent SOS.** If speech matches her safe phrase (≥ `PHRASE_MATCH_MIN`, voice ≥ `SAFE_SIMILARITY_MIN`) or she says "Hera help": **the screen must NOT change.** Immediately send the family alert (live location, plate, route) and start recording. After `SOS_CANCEL_WINDOW_SECONDS`, unless her verified voice cancels it, play the **simulated 112 message**. **She cancels in one of two ways:** saying "Hera cancel" (voice ≥ `CANCEL_SIMILARITY_MIN`), or **saying her safe phrase again** after the first 3 seconds (voice ≥ `SAFE_SIMILARITY_MIN`, the bar that raised the alarm). The second is the reliable one: a 6-word phrase scored her voice 0.71-0.74 on a real phone, a 2-word command 0.45-0.51. "Hera help" never cancels. The family is told it was cancelled, and nothing about it shows on the Ride screen. Then play the **simulated 112 message** in Kannada, Hindi, then English: *"Automated alert from Hera on behalf of Riya. Woman in danger in auto KA 05 AB 1234 near Hebbal flyover, heading north. She speaks Hindi."* The driver's voice can never cancel.

7. **End ride.** Wake phrase plus "ride khatam": speak the fare in both languages, then ask "Kuch report karna hai?" If she describes an incident, draft a Kannada and English complaint with time, plate, route, fare and her words (**only if time**).

---

## 6. Error handling

| Situation | Behaviour |
|---|---|
| **Noise** | Noise suppression on; ignore sounds under `MIN_SPEECH_MS`, music and horns. Low transcription confidence → say "Phir se boliye" or "Matte heli" to that person. After two failures, show Kannada phrase chips (Stop here, Left, Right, How much?). |
| **Who spoke** | Similarity in `UNCLEAR_BAND` → fall back on language (Hindi = her, Kannada = driver); still unclear → quietly ask her "Ye aapne bola?". If voices overlap, translate nothing and say "Ek ek karke boliye". |
| **Accents** | Rely on auto language detection; read back destination, plate and fare for a yes/no. |
| **Mixed languages** | Accept code-mixed speech; keep digits as digits (`numerals_format=international`). Place names and English loanwords are left to the translation model for now: it writes them in Kannada or Latin script, and **how they sound in Kannada speech still needs a listening test**. |
| **Critical phrases (mistranslation)** | Machine translation was inconsistent in testing: the same Hindi sentence once came back as "I must do it" instead of "I need to get off". So safety-critical phrases (stop here, I need to get off, don't stop, wrong way, use the meter, left, right, straight, slow down, how much) match a **fixed, human-written Kannada list** and skip translation. Left and right match exactly only (बाएं and दाएं differ by one character). If two phrases look equally likely, or the sentence has extra words, it falls back to machine translation. **Every Kannada line must be checked by a native speaker before the demo.** |
| **Speech-to-text mishearing key words** | Pass Sarvam `keyterms` (meter, stop, get off, left, right, ...) plus the destination's name. In a live test, "मीटर" was heard as "नीट" without them and was fixed with them. |
| **Misheard destination** | Show the top three matches; she picks one by voice ("pehla", "doosra", "teesra"). |
| **Unclear yes/no** | Ask once more, then fail safe: fare stays unlocked, a safety check counts as "not OK". |
| **Cloning too slow or driver opts out** | If cloned audio takes longer than `CLONE_TIMEOUT_SECONDS`, or the driver says "no voice copy", use the neutral Bulbul voice. |
| **No network** | Queue alerts; show "alert queued". (Real SMS fallback is a production item.) |
| **Own voice echoed by speaker** | Echo cancellation on; backend drops an utterance that fuzzy-matches the last audio Hera played (≥ 90). |
| **No API keys (judges' machines)** | App still starts and shows the main screen; banner "Voice AI key not set — demo mode"; **Demo ride** button plays a scripted ride from committed assets (see section 10b). |

---

## 7. Voice and safety rules (non-negotiable)

1. Only **her** voice is ever cloned, with her consent, and **only** for the conversation (steps 3 and 4). **The driver's voice is never cloned** (team decision, 28 Nov): his words are spoken in a natural, human-sounding app voice with the chime and label. Boarding announcement, route-watch prompt and 112 message always use the **neutral, labelled app voice**.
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
- **Map strip:** Leaflet + OpenStreetMap tiles. **Plate reading:** tesseract.js, on the phone (bundled, offline). **Playback:** Web Audio queue.
- **Deploy:** Vercel (HTTPS needed for the mic; `localhost` counts as secure for Docker).
- **Docker:** `apps/web/Dockerfile` (Next.js standalone output, Node 20, port 3000).

### Backend (Sarayu) — `services/api`
- **Python 3.11 + FastAPI + WebSocket + pydantic.**
- **Speech AI, Sarvam** (base URL `https://api.sarvam.ai`, header `api-subscription-key`; keys stay on the server):
  | Job | Endpoint and model | Notes (verified in docs, 27 Nov) |
  |---|---|---|
  | Speech-to-text | `POST /speech-to-text`, multipart, model `saaras:v4`, `mode=transcribe` or `codemix`, optional `keyterms` (JSON list, up to 50) | 30 s max per request; 16 kHz mono recommended; omit `language_code` (or `unknown`) to auto-detect; returns `transcript`, `language_code`, `language_probability`. A realtime WebSocket (`/speech-to-text-realtime/ws`) exists; we use REST per VAD segment for simplicity |
  | Translation | `POST /translate`, model `sarvam-translate:v1` (default; `mayura:v1` was less consistent in our small test), `mode=formal` | fields `input`, `source_language_code`, `target_language_code`, `model`, `mode`, `numerals_format`; max 1,000 chars; response field `translated_text`. Machine translation takes about 1.2 s, the slowest step; fixed phrases skip it |
  | Neutral TTS | `POST /text-to-speech`, model `bulbul:v4-flash` | returns `audios[0]` base64; Kannada voices include `chetan_kn_conversation`, `chaitra_kn_conversation`; Hindi e.g. `simran_hi_assistant`. **Verify voice names.** `output_audio_codec` can be `opus` (needed for Telegram voice) |
  | Voice cloning (beta) | `POST /voices/create` (multipart: `file`, `name`, `language`) → `voice_id`; then `POST /voices/clone` with `voice_id` or `ref_audio`, `text`, `language_code` | Kannada and Hindi supported; **cross-lingual** supported; reference clip 10–15 s recommended, inline `ref_audio` max 15 s; 1,000 chars per generate. Exact `ref_audio` encoding was not stated, so test it first |
  - Cost (pay-as-you-go): STT ₹0.49/min; translate ₹2 per 1k chars; Bulbul v4-flash ₹2 per 1k chars; cloning ₹2 per 1k chars. Signup gives ₹100 credits. Rate limits: 60 requests/min on REST endpoints.
- **Wispr Flow API (our Wispr-in-the-app path), behind `STT_PROVIDER`:** invite-only; contact `enterprise@wisprflow.ai`. Server-side call: `POST https://platform-api.wisprflow.ai/api/v1/dash/api` with `Authorization: Bearer <WISPR_API_KEY>`, body `audio` (base64, 16 kHz WAV, max 25 MB or 6 min) and `language` (e.g. `["hi","en"]`, a list of several codes keeps auto-detection; a list of one forces that language). Response has `text` and `detected_language`. Docs do **not** name Hindi, Kannada, Tamil or Telugu, so ask Wispr before relying on it. Warm-up: `GET .../warmup_dash`.
- **Speaker verification:** SpeechBrain ECAPA (`speechbrain/spkrec-ecapa-voxceleb`), CPU torch. Model downloads at startup; **if the download or load fails, the backend still starts with language routing.**
- **Phrase matching:** `rapidfuzz` (`token_set_ratio`).
- **Alerts: Telegram Bot API** (free, no KYC or DLT, works in India). `sendMessage`, `sendLocation` with `live_period`, and `sendVoice` (OGG Opus) for the recording and the spoken 112 message. `ALERTS_MODE=mock|telegram`; `mock` is the default and needs no keys. For production, use MSG91 or Exotel SMS after DLT registration.
- **WhatsApp share (a convenience, not the alert).** On the start-ride confirm screen a "Share the number on WhatsApp" link opens `https://wa.me/?text=...` with the plate and the time already typed; she chooses who to send it to and taps Send herself, before the ride. It uses no phone number and sends nothing to Hera's server. It is **not** the safety alert: WhatsApp only sends after a tap, so it cannot be silent or hands-free. The silent alert stays on Telegram. A WhatsApp Business API alert was considered and left for the launch plan (24-hour reply window, approved templates, business verification, per-message cost).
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
| `POST /plate/read` | a short clip of her saying the number plate → `{ "plate": "KA05AB1234" \| null }` |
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
    "speaker_model": "fallback"     // "loaded" | "fallback" ("fallback" = still downloading, failed, or off: language routing is used)
  }
}

// POST /setup/enroll   (multipart: clips[]=3 wav files, consent=true)
→ { "voiceprint": "<base64 embedding or null>", "voice_id": null, "cloning": "ok|unavailable", "voice_sample": "<base64 wav ~10 s or null>" }

// POST /setup/phrases  (multipart: wake[]=3 wav, safe[]=3 wav, end[]=3 wav OPTIONAL, voiceprint=<b64>)
→ { "accepted": true, "wake_text": "chalo meera ride shuru karo", "safe_text": "amma kal neeli saree dhulwa dena", "end_text": "shaam ko chai peene chalenge" /* or null if she did not record one */, "reason": null, "field": null, "message": null }
// accepted=false, reason: "too_short" | "too_similar" | "not_consistent"

// POST /wake/check    (JSON)
{ "audio_b64": "...", "wake_text": "chalo meera", "voiceprint": "<b64 or null>" }
→ { "matched": true, "similarity": 0.81, "text_score": 92 }

// POST /ride/start   (JSON)
{
  "language": "hi-IN",
  "contacts": [ { "label": "Mom" }, { "label": "Priya" } ],
  "wake_text": "chalo meera ride shuru karo", "safe_text": "amma kal neeli saree dhulwa dena",
  "end_text": "shaam ko chai peene chalenge",   // optional: her own end-of-ride phrase (omit or null = built-in words)
  "voiceprint": "<b64 or null>", "voice_id": null,
  "voice_sample": "<b64 wav from /setup/enroll, or null>", "clone_consent": true,   // cloning needs both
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

{ "type": "fare", "state": "quoted", "meter": 126, "quoted": null, "destination": null, "distance_km": null }   // state: "quoted" | "locked" | "disputed"; destination and distance_km are set (on every fare event of the ride) when the place she named was found on the map, else null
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

**Demo ride (built and tested, backend, 28 Nov; shape changed 28 Nov after the first run with the real frontend).** Deepak: `GET /demo/ride` returns a full scripted ride that needs **no keys, no microphone and no audio**. Play it from the **Demo ride** button. It has `title`, `description`, `ride` (plate, language, place names), `duration_s`, `audio_base_url` and three lists:
- `events`: timed entries `{at, event}` only (`at` = seconds from the start, in order). Each `event` is a server event in the **exact live WebSocket shape**: feed it to the same handler as live events. It includes `transcript` (her Hindi sentence with its Kannada translation, then a driver line with its Hindi translation), `fare` (quoted, then locked at ₹126), `route_alert` + `ask_user` (the detour question, answered OK) and `sos_state`. **Every entry has an `event`**, so `script.events.some((e) => e.event.type ...)` is safe.
- `captions`: what Hera would **say**, as text, each `{at, id, speaker, lang, text, label, target, voice, audio_url}`. The live server sends these as `play_audio` events with audio; the text-only demo has none, so show the text (a bubble labelled "Hera" or "Translated · AI voice"). `target: "earphone"` is the driver's words for her earphones. `audio_url` is `null` until demo audio exists. Optional to render: the demo plays without them.
- `summary`: `{at, fare_locked, duration_s, alerts}`, the end-of-ride summary (the same shape `POST /ride/end` returns): show it on the Summary screen at `at`. It is `null` if the script has none.
The silent alarm appears only as `sos_state` events (`alerting`, `countdown`, then `simulated_112` 20 s later): **log them, never show them on the Ride screen**. The story: boarding announcement, her Hindi sentence translated to Kannada, the fare quoted and locked, the driver's line translated for her, a detour question she answers OK, the silent alarm, the end of the ride with the summary. Tests check every entry against the contract and compare the script with what the real ride sends, so it cannot drift. The Kannada and Hindi lines are unchecked by a native speaker.

**Without a speech key** `POST /ride/start` returns `announcement: null`, and the socket sends one `error` event with code `key_not_set` right after `armed`. That is expected: show the "Voice AI key not set" banner, do not treat it as a failure. A detour question is still asked (as text), and an unanswered one still escalates to the alarm after 20 s.

**Setup endpoints (built and tested, backend, 28 Nov).** Deepak: this is what the setup screen can rely on.
- Send `multipart/form-data` with audio files (16 kHz mono WAV, 30 s at most each). Field names work **with or without `[]`**: `clips` or `clips[]`, `wake` or `wake[]`, `safe` or `safe[]`.
- `POST /setup/enroll`: three `clips` plus `consent=true` (also `1`, `on`, `yes`). It needs no speech key. If the speaker model is **loaded** (`/health` → `speaker_model: "loaded"`) it returns her **voiceprint**: a base64 string (about 2.5 KB) that is **numbers only** (model name, her voice vector, her own and other-voices calibration levels). **Store it on her device** and send it back in `/wake/check` and `/ride/start` (it is never kept on the server). `voice_id` is still `null` and `cloning` is `"unavailable"` (cloning is not built). If the model is **not** loaded (still downloading, or no network) it answers 200 with `{"voiceprint": null, "voice_id": null, "cloning": "unavailable"}`: carry on, the ride then tells her from the driver by language. Without consent it is a 422. Enrolment 422s with the model loaded: `recording_too_short` (each clip needs about 1.5 s of speech), `bad_audio`. **A voice check that cannot be built no longer blocks setup:** when her three clips don't make a reliable voiceprint (they don't sound like one voice, or hers doesn't stand apart from other voices) it answers 200 with `voiceprint: null` and `voice_check: "unreliable"` (the ride then tells her from the driver by language, the documented fallback; tell her so and offer to read the sentences again). `voice_check` is `"ok"` (voiceprint made), `"unreliable"`, or `"unavailable"` (no speaker model at the moment).
  - **Her cloning sample (added 28 Nov).** If the speech key is set and her clips are usable, the response also has `"cloning": "ok"` and `voice_sample`: a base64 WAV of about 10 s (her three clips joined, silence trimmed). **Store it on her device (IndexedDB) next to the voiceprint** and send it as `voice_sample`, with `clone_consent: true`, in every `/ride/start`. Nothing is saved on the server or at Sarvam (`voice_id` stays `null`). If it is `"unavailable"` (no key, or clips too short) carry on: the ride just uses the neutral voice. **In the ride:** with her sample and consent, her sentences to the driver are spoken in her own voice (in Kannada): `play_audio` with `voice: "cloned"`. **The driver's voice is never cloned**: his sentences to her are spoken in a natural, human-sounding male app voice (`voice: "neutral"`, Hindi or English). Both keep the chime and the "Translated · AI voice" label. If cloning her voice takes longer than 3 s or fails, that sentence is spoken in the human-sounding Kannada app voice instead (`voice: "neutral"`): show the label either way. The boarding announcement, fare and route announcements, the alarm and the simulated 112 message always use the plainer announcement voice.
- `POST /plate/read` (JSON `{"audio_b64": "<wav>"}`, 200 `{"plate": "KA05AB1234"}` or `{"plate": null}`): she **says the number plate** instead of using the camera. One speech-to-text call, no ride needed. It understands "K A zero five A B one two three four", "के ए शून्य पाँच ए बी एक दो तीन चार", digits said as digits, "double / triple", and Devanagari numerals; the state code must be a real one and the district not 00. `null` means no plate-shaped number could be made of it: ask her to say it one letter or digit at a time, or to type it. Errors as for `/wake/check` (`bad_audio`, `empty_recording`, 413, 503 `key_not_set`). What she said is never logged. **The app always reads the plate back ("KA 05 AB 1234, sahi hai?") before the ride starts**, whichever way it was given.
- **Plate by camera (frontend only, no endpoint):** the camera opens **inside Hera** (no phone camera app, so nothing reaches her gallery). Frames are read **on her phone** with tesseract.js (bundled under `/ocr`, so it works offline and with no keys), by themselves or on "Read now"; no photo is taken, saved or uploaded, and the moment a plate is found or she closes it the camera is off and the picture is gone. Because OCR confuses look-alikes (O/0, I/1, B/8, S/5), each position of an Indian plate is known to be a letter or a digit and the look-alike is corrected (at most two corrections; otherwise she is asked to type). Tested on 24 generated photos of plates on an auto body (varied size, tilt, blur, dimness, noise, one- and two-line plates): 20 read correctly, 3 gave nothing, 1 was confidently wrong (a `5` read as `3`); **not yet tested on real plates**, and a dirty, bent or night-time plate will do worse. The read-back is the safety net.
- **Captions and audio of the conversation (decided 28 Nov after a live test).** Captions are in **her language only**: her lines show what she said, the driver's show his words translated into her language. The Kannada is not shown; it is spoken out loud for the driver (`play_audio` with `target: "speaker"`). His replies come back as **one** voice, in her language (`target: "earphone"`), never in both languages. Every translated line keeps the chime and the "Translated · AI voice" label.
- **The destination she says sets the fare (28 Nov, `app/places.py`).** Her words are written down in English two ways (translated, and spelled in English letters, because a bare place name is sometimes mistranslated: "Forum Mall" came back as "Forum Mall is open"), cleaned to a place name ("I want to go to Indiranagar Metro please" → "indiranagar metro station"), and looked up on **OpenStreetMap**: Nominatim finds the place (searched only in a box of about 45 km around where she is, so "airport" means the nearest well-known one), OSRM gives the driving distance, and the meter fare is `₹36 + ₹18/km after 2 km` of that distance. No key is needed. A result counts only if all her words are in its own name (a shop whose *address* says "Indiranagar" is not Indiranagar); of several fitting results a well-known one wins (airport, suburb), otherwise the nearest to her. **Once the place is found, the driver hears a whole Kannada sentence built around its name ("I need to go to ___" translated), not a translation of her fragment;** if the place is not found, the driver hears nothing and she is asked to say it again. The `ask_user` prompt reads the place and distance back ("Cubbon Park, about 9.7 km. The meter fare will be about ₹175. Is that okay?") so a misheard place is caught. Place not found → Hera asks her to say it again; after two misses, and whenever the map cannot be reached (no internet, slow, an error) or `PLACES_LOOKUP=off`, the **demo route (₹126)** is used, so a demo never breaks. **A wrong place can be corrected until the fare is locked:** her "no" to a quote for a place from the map, or naming another place, throws the quote away (and the road being watched) and Hera asks for / looks up the new place (`destination_again`); the driver's "no" does not, and after the fare is locked the place cannot change. Searches on the public Nominatim server are spaced at least 1.1 s apart across all rides (its one-a-second rule). The `fare` event is unchanged. **Her start point is whatever `/ride/start` `origin` says, and the route watch follows it:** with the lookup on, detours are watched only once the place is known, against the real road (OSRM's line from her start to the place); before that only long stops are watched, so a rider anywhere in India gets no false "Sab theek hai?". With the lookup off (`PLACES_LOOKUP=off`, tests) the demo route is watched, moved so it begins at her start point. The simulate buttons work either way. If the lookup falls back to the demo route (no internet), only long stops and the simulate buttons are active. The place she says goes to OpenStreetMap's public servers (no name, voice or number; never logged); these servers are for demo-scale use only. The English reading-back lines (`fare_quote_place`, `destination_unclear`) are unverified, like the other fixed lines.
- **Two conversation rules found in the 28 Nov live test.** (1) **Only a destination starts the fare quote.** The first thing she says used to be taken as the destination, so "Bhaiya, how long will it take?" got "the meter fare is about ₹126, OK?". Now a question, a remark about time or price, a route instruction ("go by the main road") or a fixed phrase is translated and spoken but does not start the quote; the next sentence that names a place does (`app/destination.py`; a sentence with "jaana hai / chalo / take me" counts as a destination even with a question tacked on). (2) **Hera must not hear itself.** The app drops microphone turns that begin or end while Hera's voice is playing, and for 0.7 s after (`lib/ride/half-duplex.ts`; hold-to-talk is always sent). The server also drops a sentence of 12+ characters that is at least 62 % like something Hera said in the last 20 s (the speech-to-text garbles Kannada echoes; measured: garbled echoes 65-100, real driver replies at most 44). Without these a laptop speaker produced made-up "driver" sentences.
- `POST /setup/phrases`: three `wake` and three `safe` recordings (a `voiceprint` field is accepted and ignored). It transcribes the six clips and applies the enrollment rules. **It answers 200 either way, so check `accepted`.** If `false`, `reason` says why and `wake_text` / `safe_text` are `null`: `too_short` (under 3 words), `not_consistent` (fewer than two of the three recordings agree, or two were silent: one muffled take is tolerated and the two that agree win), `too_similar` (the two phrases are alike, one clashes with "Hera help/cancel" or a yes/no word, or it is too much like everyday speech: choose something distinctive). When `false`, `field` (`wake` | `safe` | `end`) says which phrase to record again and `message` is a plain sentence to show her (fixed wording, never what she said): clear that phrase's three takes and take her to that step, so the same bad recordings are not sent again. If `true`, **store the two returned texts on her device** and send them back in `/ride/start` and `/wake/check`. Each attempt costs six speech-to-text calls (about ₹0.15). **Matching is by words or by sound.** Real speech is misheard word by word ("Amma main" heard as "Mom and", "start hui" as "starthui"), which fails a short phrase on word matching alone. So two takes agree, and a heard sentence matches her phrase, if the words match (`PHRASE_MATCH_MIN` 80) **or** the consonant skeleton of the whole phrase is at least `SOUND_MATCH_MIN` 85 % alike (`app/matching.py`, `sound_score`). Checked against 191 unrelated sentences: none matched; her own misheard takes did. Her voice is still checked as well (`WAKE_SIMILARITY_MIN` / `SAFE_SIMILARITY_MIN`).
  - **Her own end-of-ride phrase (optional, added 28 Nov).** Besides `wake` and `safe`, send three `end` (or `end[]`) recordings of a third personal phrase. If sent, the response also has `end_text` (otherwise `null`), checked by the same rules as the others, and it must not be too like her wake or safe phrase (`too_similar`). **Store `end_text` on her device and send it as `end_text` in `/ride/start`.** In the ride, saying it in her voice ends the ride (not while an alarm is counting down); it is never translated to the driver. Without it the built-in words ("<wake phrase> ride khatam") still end the ride, and they keep working next to her own phrase. Send exactly 3 `end` recordings or none (otherwise 422 `wrong_number_of_recordings`); each attempt then costs nine speech-to-text calls.
- `POST /wake/check` (JSON `{audio_b64, wake_text, voiceprint}`): returns `{"matched", "similarity", "text_score"}`. With a valid `voiceprint` and the model loaded, `similarity` is her **calibrated** voice score (0 to 1) and `matched` needs the words (at least 80% in order) **and** her voice (`similarity` ≥ 0.75). Another person saying her wake phrase does not match. Without a voiceprint, or while the model is not loaded or too slow (1.5 s limit per clip), `similarity` is `null` and it falls back to words plus language (Hindi or English, not Kannada), as before. A voiceprint that is damaged or was made by a different model is a 422 `bad_voiceprint`: ask her to run the setup sentences again. Every call is one speech-to-text call (₹0.49 a minute): call it only when the voice detector heard speech, never on silence.
- **Errors** are HTTP errors shaped `{"detail": {"code": "...", "message": "..."}}`. 422: `consent_required`, `wrong_number_of_recordings`, `empty_recording`, `not_a_file`, `bad_form`, `bad_audio`, `wake_text_too_short`. 413: `recording_too_long`, `audio_too_long`. **503 `key_not_set`: no speech key on the server, so show "Voice AI key not set — demo mode"**; also 503 `out_of_credits`, `rate_limited`. 502: `bad_key`, `network`, `provider_error`, `bad_response`. 504: `timeout`.

**Speaker verification (built and tested, backend, 28 Nov).** What it is and what it is not:
- SpeechBrain ECAPA (`speechbrain/spkrec-ecapa-voxceleb`) on the CPU. The model **downloads at startup in the background** (about 40 s the first time; cached in the `hera-cache` Docker volume after that). The app answers `/health` within about 2 s and never waits for it. `/health` says `speaker_model: "fallback"` until it is `"loaded"`.
- **Automatic fallback to language routing** (Hindi/English = her, Kannada = driver, as before) when the model is not loaded, fails to load, `SPEAKER_VERIFICATION=off`, no voiceprint was sent, the clip is under 0.5 s, the model is busy, or a check takes longer than 1.5 s. A voiceprint from an older model or a damaged one never stops a ride from starting.
- **In a ride** her voice decides who is speaking: score ≥ 0.75 = her; below 0.60 = the driver, whatever the language; between 0.60 and 0.75 the language decides. The safe phrase needs her voice at ≥ 0.60 and "Hera cancel" at ≥ 0.80 (the driver's voice can never cancel).
- **Calibration.** Raw ECAPA cosine is not compared with the thresholds. At enrolment her three clips give her own level (each clip against the other two), and 48 reference voices (shipped as numbers only in `services/api/app/data/reference_voices.json`) give the "other people" level; `score = clamp((cosine − others) / (hers − others))`. The reference voices are **synthetic** (Sarvam text-to-speech voices), because no real recordings of other people are in the repo.
- **Measured (clean synthetic speech, one sentence at a time, 48 voices):** her own voice passed WAKE (0.75) 94.9% of the time, SAFE (0.60) 99.3%, CANCEL (0.80) 91.3%; a different voice passed WAKE 0.4%, SAFE 0.7%, CANCEL 0.3%. Two of the 48 TTS voices are near-copies of each other and could not enrol (the check refuses them as "doesn't stand apart"). In the real container with the real model, one synthetic voice enrolled from three clips woke Hera and raised the silent alarm; a different voice saying the same words did neither (similarity 1.0 vs 0.0).
- **Not yet proven:** a real woman's voice on a phone, in an auto, with engine noise and a driver speaking at the same time. Those scores will be lower and more variable, so the thresholds are still starting points. Test on recordings made in a real auto and write the numbers down before the demo. The main risk is a **missed alarm** (her own safe phrase scoring under 0.60): if that happens in testing, lower SAFE, not raise it.

**Voice cloning (built and tested, backend, 28 Nov).** Sarvam Instant Voice Cloning (beta), sent **inline with every request**, so no voice is saved at Sarvam and nothing sits on our server. `POST /voices/clone` is a multipart form with `ref_audio`, `text`, `language_code`, `output_audio_codec`; a JSON body is refused. Limits: the reference up to 15 s (we use ≤ 12 s, at least 3 s) and 10 MB, the text up to 1,000 characters (longer is spoken neutral). Cross-language works: Hindi reference clips speak Kannada.
- **Measured live (clean synthetic voices):** a cloned Kannada sentence made from her clips scored as **her** on the speaker check (1.0, a stranger is 0.0), clones from two other voices and the neutral Kannada voice scored 0.0. Clone call alone about 1.0 s (mp3) to 2.7 s (wav, in the first test); whole path (speech to translated audio) about 3 s warm, about 6 s on the first call, and it fell back to the neutral voice once during a cold start. The 3 s limit is tight: expect an occasional neutral sentence.
- **Not proven:** that it sounds like a real woman to a human ear, with a noisy phone microphone, or from a noisy phone recording of her. Listen to real samples before the demo.
- **Consent and ethics:** her tick in setup covers her own voice and the use of her sample. **The driver's voice is never cloned**: he cannot consent, and the product does not need it. His words are spoken in a human-sounding app voice, with the chime and the label, and his audio is not kept.
- **Human-sounding voices (28 Nov).** Translated sentences use Sarvam's `conversational` personas matched to who is talking (`config.TRANSLATION_VOICES`, chosen by ear on 28 Nov: `amit_hi_conversational` for the driver's Hindi, `chetan_kn_conversation` for Kannada, `dev_en_conversational` for English; the Kannada one is a man's voice, so her Kannada is a man's voice whenever her own cloned voice is not used), at Bulbul's native 24 kHz. The announcements (boarding, fare, route, 112) keep the plainer `NEUTRAL_VOICES`. `pace` and `temperature` are left at the provider's defaults until a listening test picks values. **Chosen by listening to samples on a computer, not measured; not yet judged on a phone speaker in an auto.**

**Behaviour that is built and tested (backend, 28 Nov).** Deepak: these are what the socket will actually send.
- `POST /ride/start` creates the ride and starts it at once. It returns `ride_id`, `ws_url` and the Kannada boarding `announcement` (`announcement` is `null` if speech isn't configured). Wake and safe phrases must be at least 3 words, otherwise HTTP 422. The announcement is **not** repeated over the socket. `POST /ride/end` ends it and returns the summary; an unknown ride id is HTTP 404.
- On connect the socket sends `status`, then `{"type":"sos_state","state":"armed"}` (log only). An unknown `ride_id` gets an `error` (`unknown_ride`) and the socket closes.
- **The first thing she says that names a place is the destination.** Hera translates it, then sends `fare` (`quoted`), an `ask_user` for her and a `play_audio` for the driver. `meter` comes from the real road distance to the place she named (next bullet); only when that cannot be done is it the demo route's ₹126.
- **Fare amounts:** the amount to show for a `locked` fare is `quoted` if it is present, otherwise `meter`. (`locked` with `quoted: 200` means she accepted ₹200; `locked` with `quoted: null` means the meter fare.)
- **Fare answers are by voice.** Both say yes → `locked`. The driver names an amount → `disputed` (with `quoted`), and she settles it by saying "meter se" / no (use the meter) or yes (accept). A lower quote locks at the lower price. **Open question for you and Deepak:** the demo buttons "Accept ₹X / Use meter / End ride" have no client event in this contract. Either keep it voice-only, or add `{"type":"fare_choice","choice":"accept_quote|use_meter|end_ride"}`. Nothing is changed until we agree.
- **Fixes from the first real-phone test (28 Nov).** (1) A driver's time or distance is never a price: "10 more minutes" locked the fare at ₹10. A number followed by minutes, hours or km is ignored, a number with a rupee word wins over bare numbers, and the lowest believable fare is ₹20 (`app/fare.py`). (2) **The long-stop check-in has its own words** ("The auto has been stopped for a long time. Are you okay?"), not the route-changed line, and a long stop only counts once the auto has gone 200 m from where it started (`LONG_STOP_ARM_M`): a phone on a desk or a wait at the pickup is not "stopped on the way". (3) **If she is speaking but not answering a check-in,** she gets one more 20 s window before her family is told (`ASK_EXTENSIONS`); only her voice counts, never the driver's. (4) **The check-in card on the Ride screen never says an alarm is going out** (rule 6): the driver may glance at it. (5) Phrases are compared without the nukta dot and in one Unicode form (`fold`), so सफ़र = सफर, साड़ी typed as one character or two matches; stored and shown phrases keep their spelling. (6) **Every heard utterance logs one line of numbers, never words:** where it went (`sos`, `sos_ignored`, `cancel`, `end`, `translated`, ...), who, the voice similarity, and the phrase scores against her safe and end phrases; this is how a phrase that "did nothing" is explained.
- **Route watch:** `location` events run the detour and long-stop checks; `simulate` raises the same question at once. A route question is `route_alert` (`asking`), then `ask_user` (her, quietly) and `play_audio` (the driver, in Kannada). Her yes → `route_alert` `ok`. Her no, or no answer in 20 s → `route_alert` `escalating` and then the silent alarm.
- **Silent alarm:** the only events are `sos_state` `alerting` and `countdown` at once, and `simulated_112` after 20 s (or `cancelled`). There is never a `transcript`, `play_audio`, `ask_user` or `fare` for it. **The 112 message is never sent to the phone to play aloud**: it goes to the alert channel (the demo dispatcher chat). The countdown runs on the server, so it finishes even if the phone disconnects.
- **Answers to a question** (route, fare) must be only yes/no words plus polite fillers ("haan ji", "yes please", "nahi bhaiya"). A sentence such as "traffic nahi" or "ಟ್ರಾಫಿಕ್ ಇಲ್ಲ" is conversation and is translated, never an answer.
- Anything addressed to Hera ("Hera cancel", "Hera, don't cancel") is never translated for the driver.
- **Ending by voice:** "chalo meera ride khatam" (the wake phrase, mostly there, plus "ride khatam"), only by her, and not while an alarm countdown is running.
- **Stand-ins, not final:** who is speaking comes from language (Hindi/English = her, Kannada = the driver) until speaker verification is built, so "her voice" is not really checked yet. Voices are the neutral voice (`voice: "neutral"`, label "Translated · AI voice") until cloning is built. Alerts go to Telegram only when `ALERTS_MODE=telegram`, a bot token **and** at least one chat id are set; otherwise they go to an in-memory mock.
- **`GET /health` reports what is really in use**, not just the setting: `alerts_mode` is `telegram` only if Telegram will actually be used, and `providers.telegram` is `error` if Telegram was asked for but there is no chat to send to, or if the last delivery failed everywhere. So "I set telegram but health says mock" means something is missing; check `providers.telegram`.
- **Telegram alerts (built, tested with a fake Telegram, not yet tried on a real phone).** The family alert is a text with a map link plus a **live location pin** that follows the auto every 10 s or more while the alarm is live; a cancel notice stops the pin. The simulated 112 goes **only** to the demo dispatcher chat: a header that says it is a simulation and that no real call was made, then one voice note per language in the order Kannada, Hindi, English. Only five Telegram message methods are allowed and every request goes to api.telegram.org, so it cannot place a call. The bot token is stripped from every error. Telegram being slow or down never delays the alarm: the ride waits at most 1.5 s for a delivery, then carries on while it finishes in the background, and a failure is only logged. Family members and the dispatcher chat must send `/start` to the bot first; `python scripts/telegram_check.py` lists the chat ids.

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
| **Tomorrow afternoon** | SOS-safe UI (no visible change), Alert log, fallback chips, hold-to-talk, plate camera, Summary | Speaker verification (time-box 2 h, else language routing); voice cloning (time-box 1.5 h, else Bulbul); integration with Deepak; thresholds tuned on recorded auto noise |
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

# CLAUDE.md — apps/web (Deepak: frontend)

You are working on Hera's frontend. Read `/PRD.md` (especially sections 5, 6, 7, 9) and the root `CLAUDE.md` first. **You own everything under `apps/web/`** and `docs/wispr-log-deepak.md`. Do not edit files outside these (ask Sarayu).

## Stack
- Next.js (App Router) + TypeScript (strict) + Tailwind CSS. Package manager: `pnpm`.
- Mic: `getUserMedia` with `echoCancellation`, `noiseSuppression` on. VAD: `@ricky0123/vad-web` (Silero) gives 16 kHz mono speech segments → encode 16-bit WAV → base64.
- Map: full-screen MapLibre GL (CARTO dark tiles re-coloured to the brand) with OpenStreetMap police stations and her pinned homes. Plate: in-app camera read on the phone with tesseract.js (bundled under /ocr), or spoken (`POST /plate/read`), or typed. Audio out: Web Audio queue.
- Own code only: this is not a template with small edits (we need 300+ lines of our own).

## Commands
```bash
pnpm install
pnpm dev          # http://localhost:3000
pnpm build && pnpm start
pnpm lint
```

## Design rules
- **Mobile-sized website.** Content max-width 430 px, centred; on desktop show a phone-frame look. Mobile-first, large text, high contrast, one-handed.
- **Voice-first.** A big listening indicator (idle / listening / speaking / translating). Use normal `<input>` elements for the few typed fields (contacts) so Wispr Flow dictation works in them.
- Screens: **Setup**, **Ride** (map strip, transcript bubbles labelled "You" or "Driver", "Hold to talk" fallback, simulate buttons in a small demo drawer), **Alert log**, **Summary**.
- Every translated sentence plays after a short chime and shows **"Translated · AI voice"**.
- **Banner when keys are missing:** read `GET /health`; if `providers.sarvam == "key_not_set"` show "Voice AI key not set — demo mode". Never crash.
- **Demo ride button** on the home screen: fetches `GET /demo/ride` and plays the scripted ride. Must work with no keys and no mic.

## The silent SOS rule (most important)
When the server sends `{ "type": "sos_state", ... }`:
- **Do not change anything on the Ride screen.** No colour, text, sound, vibration, toast or animation.
- Only append the event to the in-memory log shown on the **Alert log** screen.
- No `console.log` of it in production builds.

## Contract
Mirror PRD section 9 in `lib/contract.ts` (types for every REST body and WebSocket event, plus the threshold constants). Server events you must handle: `transcript`, `play_audio`, `fare`, `route_alert`, `ask_user`, `chips`, `sos_state` (log only), `status`, `error`. Client events you send: `utterance`, `location`, `simulate`, `ping`. If the PRD changes, update this file. Never invent event or field names. If something is missing, ask Sarayu.

## What to build (checklist)
Time-boxes in brackets. Must-haves first.

**Tonight (27 Nov)**
- [ ] Scaffold, Tailwind tokens, mobile frame, the 4 screens on mock data, `lib/contract.ts`.
- [ ] `apps/web/Dockerfile` (Node 20, Next.js `output: "standalone"`, port 3000, build arg `NEXT_PUBLIC_API_URL` default `http://localhost:8000`).
- [ ] Deploy skeleton to Vercel (set `NEXT_PUBLIC_API_URL` to the HF Space URL once Sarayu has it).

**Tomorrow morning**
- [ ] Mic capture + VAD turns [1 h, then fall back to hold-to-talk with `MediaRecorder` + `AudioContext` resampling to 16 kHz]. Remember `vad-web` needs its onnx/wasm files served from `public/`.
- [ ] WebSocket client (`/ws/ride`): send `utterance` and `location`, handle every server event, reconnect with backoff.
- [ ] Transcript bubbles; playback queue (`play_audio`), chime before each translated clip.
- [ ] Map strip + simulated GPS along the mock route; **Simulate detour** and **Simulate long stop** buttons (send `simulate`, and make the simulated location veer or stop).
- [ ] Fare card (`quoted`, `locked`, `disputed` with the three buttons: Accept ₹X / Use meter / End ride).

**Tomorrow afternoon**
- [ ] SOS-safe handling (above) + **Alert log** screen.
- [ ] Fallback chips (`chips` event) and hold-to-talk (`source: "hold"`).
- [ ] Number plate by in-app camera, by voice, or typed (no QR: most autos have none). Always read it back.
- [ ] Setup flow: language, contacts, consent tick, 3 reading clips, wake phrase and safe phrase ×3 each, store voiceprint and `voice_id` in **IndexedDB** only.
- [ ] Idle listening for the wake phrase through `POST /wake/check`; on a match, call `POST /ride/start`.
- [ ] Summary screen and (only if time) complaint view.

**Tomorrow 4–6 pm**
- [ ] Final polish, accessibility pass, verify the Dockerfile from a clean clone, production deploy, test on both phones over HTTPS.
- [ ] Screen recordings for Sarayu's demo video.

## Gotchas
- Microphone needs a **secure context**: `localhost` works for Docker; deployed pages need HTTPS (Vercel does).
- **Echo:** Hera's own playback is picked up by the mic. Keep echo cancellation on; the backend also drops utterances that match the last played audio.
- Browsers can't set headers on a WebSocket; the API key is never in the browser. Only the backend talks to Sarvam, Wispr and Telegram.
- Keep voiceprint and `voice_id` out of `localStorage`, URLs and logs. IndexedDB only.
- Safari/iOS needs a user tap before audio plays; make the first tap ("Start") unlock audio.

## Done checklist (before you tell Sarayu it's ready)
- [ ] `pnpm build` and `pnpm lint` pass.
- [ ] Main screen shows with **no backend running** (banner, no crash).
- [ ] Demo ride plays end to end.
- [ ] SOS events change nothing on the Ride screen.
- [ ] Works at phone width, one-handed, over HTTPS on a real phone.
- [ ] Wispr log updated with this block's dictation, and screenshots added.
